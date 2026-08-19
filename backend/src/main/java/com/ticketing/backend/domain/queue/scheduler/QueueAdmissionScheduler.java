package com.ticketing.backend.domain.queue.scheduler;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Component
@RequiredArgsConstructor
public class QueueAdmissionScheduler {
    private static final DefaultRedisScript<Long> ADMIT_SESSION_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('ZREM', KEYS[1], ARGV[1]) == 0 then return 0 end
            redis.call('ZREM', KEYS[3], ARGV[1])
            if redis.call('EXISTS', KEYS[5]) == 0 then return 0 end
            redis.call('SADD', KEYS[2], ARGV[1])
            redis.call('HSET', KEYS[5], 'status', 'READY', 'readyAt', ARGV[2])
            redis.call('ZADD', KEYS[4], ARGV[3], ARGV[1])
            return 1
            """, Long.class);
    private final QueueProperties queueProperties;
    private final ConcertRepository concertRepository;
    private final StringRedisTemplate redisTemplate;
    private final QueueSseEmitterRegistry queueSseEmitterRegistry;

    @Value("${queue.scheduler.enabled:true}")
    private boolean schedulerEnabled;
    // TODO(Phase 5): Lua script 또는 분산 락으로 WAITING → READY 전환을 원자화한다.

    @Scheduled(fixedDelayString = "${queue.scheduler-delay-ms}")
    public void scheduledProcessQueues(){
        if (!schedulerEnabled){
            return;
        }

        processQueues();
    }

    public void processQueues() {
        List<Concert> concerts = concertRepository.findAll();

        for (Concert concert : concerts) {
            Long concertId = concert.getId();
            Instant now = Instant.now();

            expireWaitingSessions(concertId, now);
            expireReadySessions(concertId, now);
            admitWaitingSessions(concertId, now);
        }
    }

    private void expireReadySessions(Long concertId, Instant now) {
        Set<String> activeUuids = redisTemplate.opsForZSet().rangeByScore(
                QueueRedisKeys.readyExpiration(concertId), 0, now.toEpochMilli()
        );

        expireSessions(
                concertId,
                activeUuids,
                QueueSessionStatus.READY,
                "readyAt",
                queueProperties.readyTtlSeconds(),
                now
        );
    }

    private void expireWaitingSessions(Long concertId, Instant now) {
        Set<String> waitingUuids = redisTemplate.opsForZSet().rangeByScore(
                QueueRedisKeys.waitingExpiration(concertId), 0, now.toEpochMilli()
        );

        expireSessions(
                concertId,
                waitingUuids,
                QueueSessionStatus.WAITING,
                "createdAt",
                queueProperties.waitingTtlSeconds(),
                now
        );
    }

    private void expireSessions(
            Long concertId,
            Set<String> uuidValues,
            QueueSessionStatus expectedStatus,
            String timestampField,
            long ttlSeconds,
            Instant now
    ) {
        if (uuidValues == null || uuidValues.isEmpty()) {
            return;
        }

        for (String uuidValue : uuidValues) {
            UUID sessionUuid;
            try {
                sessionUuid = UUID.fromString(uuidValue);
            } catch (IllegalArgumentException e) {
                // 수정: UUID가 손상된 member는 양쪽 자료구조에서 제거해 slot 누수를 막는다.
                removeQueueMembership(concertId, uuidValue);
                continue;
            }

            Map<Object, Object> fields = redisTemplate.opsForHash()
                    .entries(QueueRedisKeys.session(sessionUuid));

            if (fields.isEmpty()) {
                // 수정: exit 뒤 남은 stale ZSET/SET member를 정리한다.
                removeQueueMembership(concertId, uuidValue);
                continue;
            }

            if (!expectedStatus.name().equals(String.valueOf(fields.get("status")))) {
                // 수정: 반대 상태의 정상 membership은 건드리지 않고 현재 컬렉션의 stale member만 제거한다.
                removeUnexpectedMembership(concertId, uuidValue, expectedStatus);
                continue;
            }

            if (isExpired(fields, timestampField, ttlSeconds, now)) {
                expireSession(sessionUuid, concertId, fields);
            }
        }
    }

    private void expireSession(
            UUID sessionUuid,
            Long concertId,
            Map<Object, Object> fields
    ) {
        String sessionKey = QueueRedisKeys.session(sessionUuid);

        // 1. 상태를 먼저 EXPIRED로 기록한다.
        redisTemplate.opsForHash().put(
                sessionKey,
                "status",
                QueueSessionStatus.EXPIRED.name()
        );

        // 2. 어느 상태에서 왔든 두 컬렉션에서 모두 제거한다.
        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.waiting(concertId),
                sessionUuid.toString()
        );
        redisTemplate.opsForSet().remove(
                QueueRedisKeys.active(concertId),
                sessionUuid.toString()
        );
        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.waitingExpiration(concertId),
                sessionUuid.toString()
        );
        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.readyExpiration(concertId),
                sessionUuid.toString()
        );

        // 3. 발급된 토큰이 있다면 무효화한다.
        Object token = fields.get("admissionToken");
        if (token != null) {
            redisTemplate.delete(QueueRedisKeys.token(token.toString()));
        }

        // 4. 새 대기열 입장을 허용하도록 중복 입장 index를 지운다.
        Long userId = findUserId(fields);
        if (userId != null) {
            redisTemplate.delete(
                    QueueRedisKeys.userConcertSession(userId, concertId)
            );
        }

        // 5. SSE로 EXPIRED를 알린다.
        queueSseEmitterRegistry.send(
                sessionUuid,
                new QueueStatusResponse(
                        sessionUuid,
                        null,
                        null,
                        null,
                        QueueSessionStatus.EXPIRED
                )
        );

        // EventSource는 서버가 stream을 닫으면 자동 재연결한다.
        // terminal event를 수신한 클라이언트가 close()하도록 두어, exit 직후의 재연결을 막는다.

        // 6. 즉시 HASH를 지우지 않고 잠시 보관한다.
        redisTemplate.expire(
                sessionKey,
                Duration.ofSeconds(
                        queueProperties.expiredSessionRetentionSeconds()
                )
        );
    }

    private boolean isExpired(
            Map<Object, Object> fields,
            String timestampField,
            long ttlSeconds,
            Instant now
    ) {
        Object timestampValue = fields.get(timestampField);
        if (timestampValue == null) {
            // 수정: 필수 시간 필드가 없으면 session이 slot을 영구 점유하지 않도록 만료 처리한다.
            return true;
        }

        try {
            Instant startedAt = Instant.parse(timestampValue.toString());
            return !now.isBefore(startedAt.plusSeconds(ttlSeconds));
        } catch (DateTimeParseException e) {
            // 수정: 손상된 시간 형식도 정상 대기열을 막지 않도록 만료 처리한다.
            return true;
        }
    }

    private void removeQueueMembership(Long concertId, String uuidValue) {
        redisTemplate.opsForZSet().remove(QueueRedisKeys.waiting(concertId), uuidValue);
        redisTemplate.opsForSet().remove(QueueRedisKeys.active(concertId), uuidValue);
        redisTemplate.opsForZSet().remove(QueueRedisKeys.waitingExpiration(concertId), uuidValue);
        redisTemplate.opsForZSet().remove(QueueRedisKeys.readyExpiration(concertId), uuidValue);
    }

    private void removeUnexpectedMembership(
            Long concertId,
            String uuidValue,
            QueueSessionStatus expectedStatus
    ) {
        if (expectedStatus == QueueSessionStatus.WAITING) {
            redisTemplate.opsForZSet().remove(QueueRedisKeys.waiting(concertId), uuidValue);
            redisTemplate.opsForZSet().remove(QueueRedisKeys.waitingExpiration(concertId), uuidValue);
            return;
        }

        redisTemplate.opsForSet().remove(QueueRedisKeys.active(concertId), uuidValue);
        redisTemplate.opsForZSet().remove(QueueRedisKeys.readyExpiration(concertId), uuidValue);
    }

    private Long findUserId(Map<Object, Object> fields) {
        Object userIdValue = fields.get("userId");
        if (userIdValue == null) {
            return null;
        }

        try {
            return Long.valueOf(userIdValue.toString());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private void admitWaitingSessions(Long concertId, Instant now) {
        String waitingKey = QueueRedisKeys.waiting(concertId);
        String activeKey = QueueRedisKeys.active(concertId);

        Long activeCount = redisTemplate.opsForSet().size(activeKey);
        long currentActive = activeCount != null ? activeCount : 0;

        long availableSlots = queueProperties.maxConcurrent() - currentActive;
        if (availableSlots <= 0) {
            return;
        }

        long admitCount = Math.min(
                queueProperties.admitRatePerSecond(),
                availableSlots
        );

        Set<String> waitingUuids = redisTemplate.opsForZSet()
                .range(waitingKey, 0, admitCount - 1);

        if (waitingUuids == null || waitingUuids.isEmpty()) {
            return;
        }

        for (String uuidValue : waitingUuids) {
            admitOneSession(concertId, uuidValue, now);
        }
    }

    private void admitOneSession(Long concertId, String uuidValue, Instant now) {
        UUID sessionUuid;
        try {
            sessionUuid = UUID.fromString(uuidValue);
        } catch (IllegalArgumentException e) {
            // 수정: 잘못된 member는 대기열에서 제거해 다음 Scheduler 실행을 막지 않게 한다.
            redisTemplate.opsForZSet().remove(QueueRedisKeys.waiting(concertId), uuidValue);
            return;
        }

        String sessionKey = QueueRedisKeys.session(sessionUuid);
        Long admitted = redisTemplate.execute(ADMIT_SESSION_SCRIPT,
                List.of(QueueRedisKeys.waiting(concertId), QueueRedisKeys.active(concertId),
                        QueueRedisKeys.waitingExpiration(concertId), QueueRedisKeys.readyExpiration(concertId), sessionKey),
                uuidValue, now.toString(), String.valueOf(now.plusSeconds(queueProperties.readyTtlSeconds()).toEpochMilli()));
        if (!Long.valueOf(1L).equals(admitted)) {
            return;
        }
        queueSseEmitterRegistry.send(
                sessionUuid,
                new QueueStatusResponse(
                        sessionUuid,
                        null,
                        null,
                        null,
                        QueueSessionStatus.READY
                )
        );

        // READY 수신 후 프론트/Gatling이 SSE를 닫고 다음 단계로 진행한다.
        // 여기서 서버가 먼저 complete하면 EventSource 재연결과 exit 삭제가 경합할 수 있다.
    }
}
