package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import com.ticketing.backend.global.observability.TicketingMetrics;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.List;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class QueueAdmissionService {
    private static final long CLAIM_TTL_SECONDS = 60;
    private static final DefaultRedisScript<String> CLAIM_ADMISSION_SCRIPT = new DefaultRedisScript<>("""
            local sessionUuid = redis.call('GET', KEYS[1])
            if not sessionUuid then return 'N' end
            local userId = redis.call('HGET', KEYS[2], 'userId')
            local concertId = redis.call('HGET', KEYS[2], 'concertId')
            local status = redis.call('HGET', KEYS[2], 'status')
            local activeToken = redis.call('HGET', KEYS[2], 'admissionToken')
            if not userId or not concertId or status ~= 'READY' or activeToken ~= ARGV[1] then return 'N' end
            if userId ~= ARGV[2] then return 'F' end
            if not redis.call('SET', KEYS[3], sessionUuid, 'NX', 'EX', tonumber(ARGV[3])) then return 'C' end
            return 'O:' .. sessionUuid .. ':' .. userId .. ':' .. concertId
            """, String.class);
    private static final DefaultRedisScript<Long> COMPLETE_ADMISSION_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('GET', KEYS[1]) ~= ARGV[1] then return 0 end
            if redis.call('HGET', KEYS[3], 'admissionToken') ~= ARGV[2] then return 0 end
            if redis.call('GET', KEYS[5]) ~= ARGV[1] then return 0 end
            redis.call('DEL', KEYS[1])
            redis.call('SREM', KEYS[2], ARGV[1])
            redis.call('DEL', KEYS[3])
            redis.call('DEL', KEYS[4])
            redis.call('DEL', KEYS[5])
            return 1
            """, Long.class);
    private final StringRedisTemplate redisTemplate;
    private final TicketingMetrics metrics;

    public QueueAdmission validate(String token, Long currentUserId) {
        if (!StringUtils.hasText(token)) {
            throw new QueueAdmissionDeniedException(
                    "대기열 입장 토큰이 필요합니다."
            );
        }
        String sessionUuidValue = redisTemplate.opsForValue().get(QueueRedisKeys.token(token));
        if (!StringUtils.hasText(sessionUuidValue)) {
            throw new QueueAdmissionDeniedException("유효하지 않거나 만료된 대기열 입장 토큰입니다.");
        }
        UUID sessionUuid;
        try {
            sessionUuid = UUID.fromString(sessionUuidValue);
        } catch (IllegalArgumentException e) {
            throw new QueueAdmissionDeniedException("유효하지 않은 대기열 입장 토큰입니다.");
        }

        String result = redisTemplate.execute(
                CLAIM_ADMISSION_SCRIPT,
                List.of(QueueRedisKeys.token(token), QueueRedisKeys.session(sessionUuid), QueueRedisKeys.admissionClaim(token)),
                token, currentUserId.toString(), String.valueOf(CLAIM_TTL_SECONDS)
        );
        if (result == null || "N".equals(result)) {
            metrics.queueAdmission("denied");
            throw new QueueAdmissionDeniedException("유효하지 않거나 만료된 대기열 입장 토큰입니다.");
        }
        if ("F".equals(result)) {
            metrics.queueAdmission("wrong_user");
            throw new QueueAdmissionDeniedException("다른 사용자의 대기열 입장 토큰입니다.");
        }
        if ("C".equals(result)) {
            metrics.queueAdmission("already_claimed");
            throw new QueueAdmissionDeniedException("이미 예매 처리 중인 대기열 입장 토큰입니다.");
        }
        String[] values = result.split(":");
        if (values.length != 4 || !"O".equals(values[0])) {
            throw new QueueAdmissionDeniedException("유효하지 않은 대기열 입장 토큰입니다.");
        }

        metrics.queueAdmission("claimed");
        return new QueueAdmission(
                UUID.fromString(values[1]),
                Long.valueOf(values[2]),
                Long.valueOf(values[3]),
                token
        );
    }

    // 예매 성공 뒤에만 호출한다. READY 세션의 token, active slot, claim을 함께 정리한다.
    public void completeAdmission(QueueAdmission admission) {
        Long completed = redisTemplate.execute(
                COMPLETE_ADMISSION_SCRIPT,
                List.of(
                        QueueRedisKeys.token(admission.token()),
                        QueueRedisKeys.active(admission.concertId()),
                        QueueRedisKeys.session(admission.sessionUuid()),
                        QueueRedisKeys.userConcertSession(admission.userId(), admission.concertId()),
                        QueueRedisKeys.admissionClaim(admission.token())
                ),
                admission.sessionUuid().toString(), admission.token()
        );
        if (!Long.valueOf(1L).equals(completed)) {
            metrics.queueAdmission("complete_failed");
            throw new IllegalStateException("대기열 입장 권한 소비 상태가 변경되었습니다.");
        }
        metrics.queueAdmission("completed");
    }

    public void releaseAdmissionClaim(QueueAdmission admission) {
        redisTemplate.delete(QueueRedisKeys.admissionClaim(admission.token()));
        metrics.queueAdmission("released");
    }

}
