package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.*;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.QueueAdmissionNotReadyException;
import com.ticketing.backend.global.exception.QueueSessionExpiredException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.Base64;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

@Service
public class QueueService {

    private static final String ADMISSION_TOKEN_FIELD = "admissionToken";

    private final StringRedisTemplate redisTemplate;
    private final ConcertRepository concertRepository;
    private final QueueProperties queueProperties;
    private final SecureRandom secureRandom = new SecureRandom();


    public QueueService(
            StringRedisTemplate redisTemplate, ConcertRepository concertRepository, QueueProperties queueProperties
    ) {
        this.redisTemplate = redisTemplate;
        this.concertRepository = concertRepository;
        this.queueProperties = queueProperties;
    }

    public QueueEnterResponse enter(Authentication authentication, QueueEnterRequest request) {
        Long userId = authenticatedUserId(authentication);
        Concert concert = concertRepository.findById(request.concertId())
                .orElseThrow(() -> new EntityNotFoundException("콘서트를 찾을 수 없습니다."));
        Long concertId = concert.getId();
        String indexKey = QueueRedisKeys.userConcertSession(userId, concertId);
        String existingUuidValue = redisTemplate.opsForValue().get(indexKey);

        if (existingUuidValue != null) {
            try {
                UUID existingUuid = UUID.fromString(existingUuidValue);

                QueueEnterResponse existingResponse = findReusableSession(userId, concertId, existingUuid);
                if (existingResponse != null) {
                    // 수정: 유효한 기존 세션은 삭제하지 않고 그대로 재사용한다.
                    return existingResponse;
                }
            } catch (IllegalArgumentException e) {
                // 수정: 잘못된 UUID 문자열은 stale index로 보고 아래에서 정리한다.
            }
        }

        // 수정: index가 stale인 경우에도 새 세션 생성 흐름을 계속 진행한다.
        redisTemplate.delete(indexKey);

        UUID uuid = UUID.randomUUID();
        String waitingKey = QueueRedisKeys.waiting(concertId);
        Long sequence = Objects.requireNonNull(
                redisTemplate.opsForValue().increment(QueueRedisKeys.sequence(concertId)),
                "대기열 순번을 생성할 수 없습니다."
        );
        redisTemplate.opsForHash().putAll(
                QueueRedisKeys.session(uuid),
                Map.of(
                        "userId", userId.toString(),
                        "concertId", concertId.toString(),
                        "status", QueueSessionStatus.WAITING.name(),
                        "createdAt", Instant.now().toString()
                )
        );
        Boolean added = redisTemplate.opsForZSet().add(
                waitingKey,
                uuid.toString(),
                sequence.doubleValue()
        );
        if (!Boolean.TRUE.equals(added)) {
            redisTemplate.delete(QueueRedisKeys.session(uuid));
            throw new IllegalStateException("대기열에 세션을 추가할 수 없습니다.");
        }

        redisTemplate.opsForValue().set(indexKey, uuid.toString());

        // 수정: ZSET 순번은 0부터 시작하므로 API 응답에는 반드시 1을 더한다.
        Long rank = Objects.requireNonNull(
                redisTemplate.opsForZSet().rank(waitingKey, uuid.toString()),
                "대기열 순번을 조회할 수 없습니다."
        );
        Long totalWaiting = Objects.requireNonNull(
                redisTemplate.opsForZSet().zCard(waitingKey),
                "대기열 인원을 조회할 수 없습니다."
        );

        long position = rank + 1;
        return new QueueEnterResponse(uuid, position, totalWaiting, estimatedWaitSeconds(position));
    }

    public void exit(Authentication authentication, QueueExitRequest request) {
        QueueSession currentSession = loadOwnedSession(authentication, request.uuid());
        String uuidValue = currentSession.uuid().toString();

        // 수정: 콘서트 전체 대기열 키를 삭제하지 않고 현재 세션 UUID만 제거한다.
        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.waiting(currentSession.concertId()),
                uuidValue
        );
        redisTemplate.opsForSet().remove(
                QueueRedisKeys.active(currentSession.concertId()),
                uuidValue
        );
        Object admissionToken = redisTemplate.opsForHash()
                .get(QueueRedisKeys.session(currentSession.uuid()), ADMISSION_TOKEN_FIELD);
        if (admissionToken != null) {
            // 수정: 토큰을 아직 발급받지 않은 WAITING 세션도 정상적으로 exit할 수 있어야 한다.
            redisTemplate.delete(QueueRedisKeys.token(admissionToken.toString()));
        }
        redisTemplate.delete(QueueRedisKeys.session(currentSession.uuid()));
        redisTemplate.delete(
                QueueRedisKeys.userConcertSession(currentSession.userId(), currentSession.concertId())
        );
    }

    public QueueStatusResponse getStatus(Authentication authentication, UUID uuid) {
        QueueSession session = loadOwnedSession(authentication, uuid);

        if (session.status() != QueueSessionStatus.WAITING) {
            // 수정: READY/EXPIRED에는 대기 순번과 예상 시간이 존재하지 않는다.
            return new QueueStatusResponse(uuid, null, null, null, session.status());
        }

        String waitingKey = QueueRedisKeys.waiting(session.concertId());
        Long rank = Objects.requireNonNull(
                redisTemplate.opsForZSet().rank(waitingKey, uuid.toString()),
                "WAITING 세션의 대기 순번을 조회할 수 없습니다."
        );
        Long totalWaiting = Objects.requireNonNull(
                redisTemplate.opsForZSet().zCard(waitingKey),
                "대기열 인원을 조회할 수 없습니다."
        );

        long position = rank + 1;
        return new QueueStatusResponse(
                uuid,
                position,
                totalWaiting,
                estimatedWaitSeconds(position),
                session.status()
        );
    }

    public QueueTokenResponse issueToken(Authentication authentication, UUID uuid) {
        QueueSession currentSession = loadOwnedSession(authentication, uuid);
        return switch (currentSession.status()) {
            case READY -> createAdmissionToken(currentSession);
            case WAITING -> throw new QueueAdmissionNotReadyException(
                    "아직 입장 가능한 상태가 아닙니다."
            );
            case EXPIRED -> throw new QueueSessionExpiredException(
                    "만료된 대기열 세션입니다."
            );
        };
    }

    private QueueTokenResponse createAdmissionToken(QueueSession session) {
        // TODO(Phase 5): 다중 인스턴스에서는 이전 토큰 삭제·신규 토큰 저장·HASH 갱신을 Lua로 원자화한다.
        String sessionKey = QueueRedisKeys.session(session.uuid());

        Object previousToken = redisTemplate.opsForHash()
                .get(sessionKey, ADMISSION_TOKEN_FIELD);

        if (previousToken != null) {
            // 수정: 재발급 시 이전 token → session UUID 매핑을 먼저 제거해 하나만 유효하게 한다.
            redisTemplate.delete(QueueRedisKeys.token(previousToken.toString()));
        }

        byte[] bytes = new byte[32];
        secureRandom.nextBytes(bytes);
        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);

        redisTemplate.opsForValue().set(
                QueueRedisKeys.token(token),
                session.uuid().toString(),
                Duration.ofSeconds(queueProperties.tokenTtlSeconds())
        );

        // 수정: session HASH의 토큰 값이 현재 유효 토큰의 기준점이다.
        // 이후 Booking Filter는 이 값과 요청 토큰을 비교해 이전 토큰을 거절한다.
        redisTemplate.opsForHash().put(sessionKey, ADMISSION_TOKEN_FIELD, token);

        return new QueueTokenResponse(token,
                session.concertId(),
                LocalDateTime.now().plusSeconds(queueProperties.tokenTtlSeconds()));
    }

    private QueueSession loadOwnedSession(Authentication authentication, UUID uuid) {
        Long currentUserId = authenticatedUserId(authentication);

        Map<Object, Object> fields = redisTemplate.opsForHash()
                .entries(QueueRedisKeys.session(uuid));

        if (fields.isEmpty()) {
            throw new EntityNotFoundException("대기열 세션을 찾을 수 없습니다.");
        }

        Long sessionUserId = requiredLongField(fields, "userId");

        if (!currentUserId.equals(sessionUserId)) {
            throw new ForbiddenException("다른 사용자의 대기열 세션에 접근할 수 없습니다.");
        }

        Long concertId = requiredLongField(fields, "concertId");

        QueueSessionStatus status;
        try {
            status = QueueSessionStatus.valueOf(requiredField(fields, "status"));
        } catch (IllegalArgumentException e) {
            throw new IllegalStateException("대기열 세션 상태가 올바르지 않습니다.", e);
        }

        return new QueueSession(uuid, sessionUserId, concertId, status);
    }

    private Long authenticatedUserId(Authentication authentication) {
        if (authentication == null) {
            throw new UnauthorizedException("인증 정보가 없습니다.");
        }

        Object principal = authentication.getPrincipal();
        if (!(principal instanceof AuthenticatedUser authenticatedUser)) {
            throw new UnauthorizedException("유효하지 않은 인증 정보입니다.");
        }

        return authenticatedUser.getId();
    }

    private QueueEnterResponse findReusableSession(Long userId, Long concertId, UUID uuid) {
        String sessionKey = QueueRedisKeys.session(uuid);
        Object storedUserId = redisTemplate.opsForHash().get(sessionKey, "userId");
        Object storedConcertId = redisTemplate.opsForHash().get(sessionKey, "concertId");
        Object storedStatus = redisTemplate.opsForHash().get(sessionKey, "status");

        if (!userId.toString().equals(storedUserId)
                || !concertId.toString().equals(storedConcertId)
                || !QueueSessionStatus.WAITING.name().equals(storedStatus)) {
            return null;
        }

        String waitingKey = QueueRedisKeys.waiting(concertId);
        Long rank = redisTemplate.opsForZSet().rank(waitingKey, uuid.toString());
        Long totalWaiting = redisTemplate.opsForZSet().zCard(waitingKey);
        if (rank == null || totalWaiting == null) {
            return null;
        }

        long position = rank + 1;
        return new QueueEnterResponse(uuid, position, totalWaiting, estimatedWaitSeconds(position));
    }

    private long estimatedWaitSeconds(long position) {
        return (position + queueProperties.admitRatePerSecond() - 1)
                / queueProperties.admitRatePerSecond();
    }

    private String requiredField(Map<Object, Object> fields, String fieldName) {
        Object value = fields.get(fieldName);

        if (value == null) {
            throw new IllegalStateException("대기열 세션 필드가 없습니다. field=" + fieldName);
        }
        return value.toString();
    }

    private Long requiredLongField(Map<Object, Object> fields, String fieldName) {
        try {
            return Long.valueOf(requiredField(fields, fieldName));
        } catch (NumberFormatException e) {
            throw new IllegalStateException("대기열 세션 숫자 필드가 올바르지 않습니다. field=" + fieldName, e);
        }
    }

    private record QueueSession(UUID uuid, Long userId, Long concertId, QueueSessionStatus status) {
    }
}
