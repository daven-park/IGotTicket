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
    private static final String OWNER_CLIENT_ID_FIELD = "ownerClientId";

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

                QueueEnterResponse existingResponse = findExistingSession(
                        userId, concertId, request.clientId(), existingUuid
                );
                if (existingResponse != null) {
                    // 동일 사용자·콘서트는 상태와 무관하게 하나의 Queue session만 유지한다.
                    return existingResponse;
                }
            } catch (IllegalArgumentException e) {
                // 잘못된 UUID 문자열은 stale index로 보고 아래에서 정리한다.
            }
        }

        redisTemplate.delete(indexKey);
        return createWaitingSession(userId, concertId, request.clientId());
    }

    public QueueEnterResponse replace(Authentication authentication, QueueReplaceRequest request) {
        QueueSession existingSession = loadOwnedSession(authentication, request.uuid());
        if (!existingSession.concertId().equals(request.concertId())) {
            throw new ForbiddenException("다른 콘서트의 대기열 세션은 교체할 수 없습니다.");
        }

        deleteSession(existingSession);
        return createWaitingSession(existingSession.userId(), existingSession.concertId(), request.clientId());
    }

    public QueueEnterResponse takeOver(Authentication authentication, QueueTakeoverRequest request) {
        QueueSession session = loadOwnedSession(authentication, request.uuid());
        if (session.status() == QueueSessionStatus.EXPIRED) {
            throw new QueueSessionExpiredException("만료된 대기열 세션입니다.");
        }

        String sessionKey = QueueRedisKeys.session(session.uuid());
        Object previousToken = redisTemplate.opsForHash().get(sessionKey, ADMISSION_TOKEN_FIELD);
        if (previousToken != null) {
            redisTemplate.delete(QueueRedisKeys.token(previousToken.toString()));
            redisTemplate.opsForHash().delete(sessionKey, ADMISSION_TOKEN_FIELD);
        }
        redisTemplate.opsForHash().put(sessionKey, OWNER_CLIENT_ID_FIELD, request.clientId());

        return toEnterResponse(session.withOwnerClientId(request.clientId()), true, true);
    }

    private QueueEnterResponse createWaitingSession(Long userId, Long concertId, String clientId) {
        UUID uuid = UUID.randomUUID();
        String waitingKey = QueueRedisKeys.waiting(concertId);
        String indexKey = QueueRedisKeys.userConcertSession(userId, concertId);
        Instant createdAt = Instant.now();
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
                        "createdAt", createdAt.toString(),
                        OWNER_CLIENT_ID_FIELD, clientId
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
        redisTemplate.opsForZSet().add(
                QueueRedisKeys.waitingExpiration(concertId),
                uuid.toString(),
                createdAt.plusSeconds(queueProperties.waitingTtlSeconds()).toEpochMilli()
        );

        return toEnterResponse(
                new QueueSession(uuid, userId, concertId, QueueSessionStatus.WAITING, clientId),
                false,
                true
        );
    }

    public void exit(Authentication authentication, QueueExitRequest request) {
        QueueSession currentSession = loadOwnedSession(authentication, request.uuid());
        deleteSession(currentSession);
    }

    private void deleteSession(QueueSession currentSession) {
        String uuidValue = currentSession.uuid().toString();

        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.waiting(currentSession.concertId()),
                uuidValue
        );
        redisTemplate.opsForSet().remove(
                QueueRedisKeys.active(currentSession.concertId()),
                uuidValue
        );
        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.waitingExpiration(currentSession.concertId()),
                uuidValue
        );
        redisTemplate.opsForZSet().remove(
                QueueRedisKeys.readyExpiration(currentSession.concertId()),
                uuidValue
        );
        Object admissionToken = redisTemplate.opsForHash()
                .get(QueueRedisKeys.session(currentSession.uuid()), ADMISSION_TOKEN_FIELD);
        if (admissionToken != null) {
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

    public QueueTokenResponse issueToken(Authentication authentication, UUID uuid, String clientId) {
        QueueSession currentSession = loadOwnedSession(authentication, uuid);
        assertOwner(currentSession, clientId);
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

    public QueueTokenResponse issueToken(Authentication authentication, UUID uuid) {
        QueueSession currentSession = loadOwnedSession(authentication, uuid);
        return issueToken(authentication, uuid, currentSession.ownerClientId());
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

        return new QueueSession(
                uuid,
                sessionUserId,
                concertId,
                status,
                Objects.toString(fields.get(OWNER_CLIENT_ID_FIELD), null)
        );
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

    private QueueEnterResponse findExistingSession(Long userId, Long concertId, String clientId, UUID uuid) {
        String sessionKey = QueueRedisKeys.session(uuid);
        Object storedUserId = redisTemplate.opsForHash().get(sessionKey, "userId");
        Object storedConcertId = redisTemplate.opsForHash().get(sessionKey, "concertId");
        Object storedStatus = redisTemplate.opsForHash().get(sessionKey, "status");

        if (!userId.toString().equals(storedUserId) || !concertId.toString().equals(storedConcertId)) {
            return null;
        }

        QueueSessionStatus status;
        try {
            status = QueueSessionStatus.valueOf(Objects.toString(storedStatus));
        } catch (IllegalArgumentException e) {
            return null;
        }

        if (status == QueueSessionStatus.EXPIRED) {
            return null;
        }

        String ownerClientId = Objects.toString(
                redisTemplate.opsForHash().get(sessionKey, OWNER_CLIENT_ID_FIELD), null
        );
        if (ownerClientId == null) {
            // 기존 세션은 현재 요청 탭을 owner로 승격해 배포 중 세션도 안전하게 이어간다.
            ownerClientId = clientId;
            redisTemplate.opsForHash().put(sessionKey, OWNER_CLIENT_ID_FIELD, ownerClientId);
        }

        QueueSession session = new QueueSession(uuid, userId, concertId, status, ownerClientId);
        if (status == QueueSessionStatus.WAITING
                && redisTemplate.opsForZSet().rank(QueueRedisKeys.waiting(concertId), uuid.toString()) == null) {
            return null;
        }

        return toEnterResponse(session, true, clientId.equals(ownerClientId));
    }

    private QueueEnterResponse toEnterResponse(QueueSession session, boolean reused, boolean owner) {
        if (session.status() != QueueSessionStatus.WAITING) {
            return new QueueEnterResponse(
                    session.uuid(), null, null, null, session.status(), reused, owner, session.ownerClientId()
            );
        }

        String waitingKey = QueueRedisKeys.waiting(session.concertId());
        Long rank = Objects.requireNonNull(
                redisTemplate.opsForZSet().rank(waitingKey, session.uuid().toString()),
                "대기열 순번을 조회할 수 없습니다."
        );
        Long totalWaiting = Objects.requireNonNull(
                redisTemplate.opsForZSet().zCard(waitingKey),
                "대기열 인원을 조회할 수 없습니다."
        );

        long position = rank + 1;
        return new QueueEnterResponse(
                session.uuid(), position, totalWaiting, estimatedWaitSeconds(position),
                QueueSessionStatus.WAITING, reused, owner, session.ownerClientId()
        );
    }

    private void assertOwner(QueueSession session, String clientId) {
        if (!Objects.equals(session.ownerClientId(), clientId)) {
            throw new ForbiddenException("다른 탭에서 대기열 입장 권한을 사용 중입니다.");
        }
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

    private record QueueSession(
            UUID uuid, Long userId, Long concertId, QueueSessionStatus status, String ownerClientId
    ) {
        private QueueSession withOwnerClientId(String clientId) {
            return new QueueSession(uuid, userId, concertId, status, clientId);
        }
    }
}
