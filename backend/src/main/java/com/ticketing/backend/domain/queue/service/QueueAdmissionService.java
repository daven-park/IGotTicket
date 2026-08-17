package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.Map;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class QueueAdmissionService {
    private final StringRedisTemplate redisTemplate;

    private static final String USER_ID_FIELD = "userId";
    private static final String CONCERT_ID_FIELD = "concertId";
    private static final String STATUS_FIELD = "status";
    private static final String ADMISSION_TOKEN_FIELD = "admissionToken";



    public QueueAdmission validate(String token, Long currentUserId) {
        if (!StringUtils.hasText(token)) {
            throw new QueueAdmissionDeniedException(
                    "대기열 입장 토큰이 필요합니다."
            );
        }
        String sessionUuidValue = redisTemplate.opsForValue()
                .get(QueueRedisKeys.token(token));

        if (!StringUtils.hasText(sessionUuidValue)) {
            throw new QueueAdmissionDeniedException(
                    "유효하지 않거나 만료된 대기열 입장 토큰입니다."
            );
        }
        UUID sessionUuid;
        try {
            sessionUuid = UUID.fromString(sessionUuidValue);
        } catch (IllegalArgumentException e) {
            throw new QueueAdmissionDeniedException(
                    "유효하지 않은 대기열 입장 토큰입니다."
            );
        }

        Map<Object, Object> fields = redisTemplate.opsForHash()
                .entries(QueueRedisKeys.session(sessionUuid));

        if (fields.isEmpty()) {
            throw new QueueAdmissionDeniedException(
                    "유효하지 않거나 만료된 대기열 세션입니다."
            );
        }

        Long sessionUserId = requiredLongField(fields, USER_ID_FIELD);
        Long concertId = requiredLongField(fields, CONCERT_ID_FIELD);
        String status = requiredField(fields, STATUS_FIELD);
        String activeToken = requiredField(fields, ADMISSION_TOKEN_FIELD);

        if (!currentUserId.equals(sessionUserId)) {
            throw new QueueAdmissionDeniedException(
                    "다른 사용자의 대기열 입장 토큰입니다."
            );
        }
        if (!QueueSessionStatus.READY.name().equals(status)) {
            throw new QueueAdmissionDeniedException(
                    "현재 입장 가능한 대기열 상태가 아닙니다."
            );
        }
        if (!token.equals(activeToken)) {
            throw new QueueAdmissionDeniedException(
                    "현재 입장 가능한 대기열 상태가 아닙니다."
            );
        }

        return new QueueAdmission(
                sessionUuid,
                sessionUserId,
                concertId,
                token
        );
    }

    // 예매 성공 뒤에만 호출한다. READY 세션의 토큰과 active slot을 함께 정리한다.
    // TODO(Phase 5): token 검증·소비를 Lua로 원자화해 동시에 들어온 예매 요청 하나만 통과시킨다.
    public void completeAdmission(QueueAdmission admission) {
        redisTemplate.delete(QueueRedisKeys.token(admission.token()));
        redisTemplate.opsForSet().remove(
                QueueRedisKeys.active(admission.concertId()),
                admission.sessionUuid().toString());
        redisTemplate.delete(QueueRedisKeys.session(admission.sessionUuid()));
        redisTemplate.delete(QueueRedisKeys.userConcertSession(admission.userId(), admission.concertId()));
    }

    private String requiredField(Map<Object, Object> fields, String fieldName) {
        Object value = fields.get(fieldName);

        if (value == null) {
            throw new QueueAdmissionDeniedException(
                    "유효하지 않은 대기열 세션입니다."
            );
        }

        return value.toString();
    }

    private Long requiredLongField(Map<Object, Object> fields, String fieldName) {
        try {
            return Long.valueOf(requiredField(fields, fieldName));
        } catch (NumberFormatException e) {
            throw new QueueAdmissionDeniedException(
                    "유효하지 않은 대기열 세션입니다."
            );
        }
    }


}
