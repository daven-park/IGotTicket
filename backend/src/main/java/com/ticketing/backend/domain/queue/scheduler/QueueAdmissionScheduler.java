package com.ticketing.backend.domain.queue.scheduler;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.queue.service.QueueLimits;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import com.ticketing.backend.global.observability.TicketingMetrics;
import jakarta.annotation.PostConstruct;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Component
public class QueueAdmissionScheduler {
    /**
     * 콘서트 하나의 admission tick을 최대 admit-rate 명으로 제한해 한 번의 Redis 실행으로 처리한다.
     * 기존의 SCARD → ZRANGE → 세션별 EVAL(최대 5회) 왕복을 없애면서도 정원과 rate window를 함께 보장한다.
     */
    private static final DefaultRedisScript<List> ADMIT_WAITING_BATCH_SCRIPT = new DefaultRedisScript<>("""
            local maxConcurrent = tonumber(ARGV[1])
            local admitRate = tonumber(ARGV[2])
            local admittedInWindow = tonumber(redis.call('GET', KEYS[5]) or '0')
            local availableSlots = maxConcurrent - redis.call('SCARD', KEYS[2])
            local remainingRate = admitRate - admittedInWindow
            local admitLimit = math.min(availableSlots, remainingRate)
            if admitLimit <= 0 then return {} end

            local candidates = redis.call('ZRANGE', KEYS[1], 0, admitLimit - 1)
            local admitted = {}
            for _, uuid in ipairs(candidates) do
                local sessionKey = ARGV[5] .. uuid
                if redis.call('HGET', sessionKey, 'status') == 'WAITING'
                        and redis.call('ZREM', KEYS[1], uuid) == 1 then
                    redis.call('ZREM', KEYS[3], uuid)
                    redis.call('SADD', KEYS[2], uuid)
                    redis.call('HSET', sessionKey, 'status', 'READY', 'readyAt', ARGV[3])
                    redis.call('ZADD', KEYS[4], ARGV[4], uuid)
                    table.insert(admitted, uuid)
                    table.insert(admitted, redis.call('HGET', sessionKey, 'createdAt') or '')
                else
                    -- 손상되었거나 이미 전환된 waiting member가 정상 후보를 계속 막지 않도록 정리한다.
                    redis.call('ZREM', KEYS[1], uuid)
                    redis.call('ZREM', KEYS[3], uuid)
                end
            end

            local admittedCount = #admitted / 2
            if admittedCount > 0 then
                if admittedInWindow == 0 then
                    redis.call('SET', KEYS[5], admittedCount, 'PX', 1000)
                else
                    redis.call('INCRBY', KEYS[5], admittedCount)
                end
            end
            return admitted
            """, List.class);
    private static final DefaultRedisScript<Long> EXPIRE_SESSION_SCRIPT = new DefaultRedisScript<>("""
            local status = redis.call('HGET', KEYS[5], 'status')
            if status ~= ARGV[2] then return 0 end
            local expirationKey = ARGV[2] == 'WAITING' and KEYS[3] or KEYS[4]
            local expiresAt = redis.call('ZSCORE', expirationKey, ARGV[1])
            if not expiresAt or tonumber(expiresAt) > tonumber(ARGV[3]) then return 0 end
            local token = redis.call('HGET', KEYS[5], 'admissionToken')
            if token and redis.call('EXISTS', 'queue:admission:claim:' .. token) == 1 then return 0 end
            redis.call('HSET', KEYS[5], 'status', 'EXPIRED')
            redis.call('ZREM', KEYS[1], ARGV[1])
            redis.call('SREM', KEYS[2], ARGV[1])
            redis.call('ZREM', KEYS[3], ARGV[1])
            redis.call('ZREM', KEYS[4], ARGV[1])
            if token then redis.call('DEL', ARGV[4] .. token) end
            redis.call('DEL', KEYS[6])
            redis.call('EXPIRE', KEYS[5], tonumber(ARGV[5]))
            return 1
            """, Long.class);
    private final QueueProperties queueProperties;
    private final ConcertRepository concertRepository;
    private final StringRedisTemplate redisTemplate;
    private final QueueSseEmitterRegistry queueSseEmitterRegistry;
    private final TicketingMetrics metrics;
    private final QueueLimits limits;

    @Value("${queue.scheduler.enabled:true}")
    private boolean schedulerEnabled;

    public QueueAdmissionScheduler(QueueProperties queueProperties, ConcertRepository concertRepository,
                                   StringRedisTemplate redisTemplate, QueueSseEmitterRegistry queueSseEmitterRegistry,
                                   TicketingMetrics metrics) {
        this(queueProperties, concertRepository, redisTemplate, queueSseEmitterRegistry, metrics,
                QueueLimits.defaults(queueProperties));
    }

    @Autowired
    public QueueAdmissionScheduler(QueueProperties queueProperties, ConcertRepository concertRepository,
                                   StringRedisTemplate redisTemplate, QueueSseEmitterRegistry queueSseEmitterRegistry,
                                   TicketingMetrics metrics, QueueLimits limits) {
        this.queueProperties = queueProperties;
        this.concertRepository = concertRepository;
        this.redisTemplate = redisTemplate;
        this.queueSseEmitterRegistry = queueSseEmitterRegistry;
        this.metrics = metrics;
        this.limits = limits;
    }

    @PostConstruct
    void publishSchedulerSetting() {
        metrics.queueSchedulerEnabled(schedulerEnabled);
    }

    @Scheduled(fixedDelayString = "${queue.scheduler-delay-ms}")
    public void scheduledProcessQueues(){
        if (!schedulerEnabled){
            return;
        }

        processQueues();
        metrics.queueSchedulerSucceeded(Instant.now());
    }

    public void processQueues() {
        List<Concert> concerts = concertRepository.findQueueEligibleConcerts(null);
        Set<Long> eligibleConcertIds = new HashSet<>();
        for (Concert concert : concerts) {
            eligibleConcertIds.add(concert.getId());
        }
        metrics.removeInactiveRealQueueGauges(eligibleConcertIds);

        for (Concert concert : concerts) {
            Long concertId = concert.getId();
            Instant now = Instant.now();

            expireWaitingSessions(concertId, now);
            expireReadySessions(concertId, now);
            admitWaitingSessions(concertId, concert.getKind(), now);
            refreshQueueSnapshot(concertId, concert.getKind());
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
                now
        );
    }

    private void expireSessions(
            Long concertId,
            Set<String> uuidValues,
            QueueSessionStatus expectedStatus,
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

            Long userId = findUserId(fields);
            if (userId == null) {
                removeQueueMembership(concertId, uuidValue);
                continue;
            }

            Long expired = redisTemplate.execute(
                    EXPIRE_SESSION_SCRIPT,
                    List.of(
                            QueueRedisKeys.waiting(concertId),
                            QueueRedisKeys.active(concertId),
                            QueueRedisKeys.waitingExpiration(concertId),
                            QueueRedisKeys.readyExpiration(concertId),
                            QueueRedisKeys.session(sessionUuid),
                            QueueRedisKeys.userConcertSession(userId, concertId)
                    ),
                    uuidValue,
                    expectedStatus.name(),
                    String.valueOf(now.toEpochMilli()),
                    "queue:token:",
                    String.valueOf(queueProperties.expiredSessionRetentionSeconds())
            );
            if (Long.valueOf(1L).equals(expired)) {
                metrics.queueSessionExpired(expectedStatus.name().toLowerCase());
                notifyExpired(sessionUuid);
            }
        }
    }

    private void notifyExpired(UUID sessionUuid) {
        // Redis 상태 전환을 성공한 경우에만 SSE event를 보낸다.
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

    private void admitWaitingSessions(Long concertId, ConcertKind kind, Instant now) {
        List<?> admittedValues = redisTemplate.execute(
                ADMIT_WAITING_BATCH_SCRIPT,
                List.of(
                        QueueRedisKeys.waiting(concertId),
                        QueueRedisKeys.active(concertId),
                        QueueRedisKeys.waitingExpiration(concertId),
                        QueueRedisKeys.readyExpiration(concertId),
                        QueueRedisKeys.admissionRateWindow(concertId)
                ),
                String.valueOf(limits.maxConcurrent(kind)),
                String.valueOf(limits.admitRate(kind)),
                now.toString(),
                String.valueOf(now.plusSeconds(queueProperties.readyTtlSeconds()).toEpochMilli()),
                "queue:session:"
        );
        if (admittedValues == null || admittedValues.isEmpty()) {
            return;
        }

        for (int index = 0; index < admittedValues.size(); index += 2) {
            metrics.queueAdmit();
            metrics.queueAdmissionWait(admittedValues.get(index + 1).toString(), now);
            try {
                UUID sessionUuid = UUID.fromString(admittedValues.get(index).toString());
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
            } catch (IllegalArgumentException ignored) {
                // script가 UUID가 아닌 값을 반환하면 해당 이벤트만 생략한다. Redis 상태는 이미 일관되게 전환됐다.
            }
        }
    }

    private void refreshQueueSnapshot(Long concertId, ConcertKind kind) {
        long active = valueOrZero(redisTemplate.opsForSet().size(QueueRedisKeys.active(concertId)));
        Long waitingCount = redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concertId));
        long waiting = valueOrZero(waitingCount);
        long estimatedWait = limits.estimatedWaitSeconds(kind, waiting);
        metrics.updateQueueSnapshot(concertId, kind, active, waiting, estimatedWait);
    }

    private long valueOrZero(Long value) {
        return value == null ? 0 : value;
    }
}
