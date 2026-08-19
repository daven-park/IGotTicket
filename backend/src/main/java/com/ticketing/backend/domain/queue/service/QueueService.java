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
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.Base64;
import java.util.Map;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

@Service
public class QueueService {
    private static final DefaultRedisScript<String> CREATE_WAITING_SESSION_SCRIPT = new DefaultRedisScript<>("""
            local existing = redis.call('GET', KEYS[4])
            if existing then return 'E:' .. existing end
            local sequence = redis.call('INCR', KEYS[1])
            redis.call('HSET', KEYS[2], 'userId', ARGV[1], 'concertId', ARGV[2], 'status', 'WAITING', 'createdAt', ARGV[3], 'ownerClientId', ARGV[4])
            redis.call('ZADD', KEYS[3], sequence, ARGV[5])
            redis.call('SET', KEYS[4], ARGV[5])
            redis.call('ZADD', KEYS[5], ARGV[6], ARGV[5])
            return 'C:' .. redis.call('ZRANK', KEYS[3], ARGV[5]) .. ':' .. redis.call('ZCARD', KEYS[3])
            """, String.class);

    private static final DefaultRedisScript<Long> DELETE_SESSION_SCRIPT = new DefaultRedisScript<>("""
            local token = redis.call('HGET', KEYS[5], 'admissionToken')
            redis.call('ZREM', KEYS[1], ARGV[1])
            redis.call('SREM', KEYS[2], ARGV[1])
            redis.call('ZREM', KEYS[3], ARGV[1])
            redis.call('ZREM', KEYS[4], ARGV[1])
            if token then redis.call('DEL', ARGV[2] .. token) end
            redis.call('DEL', KEYS[5])
            redis.call('DEL', KEYS[6])
            return 1
            """, Long.class);

    /**
     * session HASH의 status와 WAITING ZSET의 rank를 같은 Redis 명령 단위에서 읽는다.
     * scheduler의 READY 전환은 ZSET 삭제와 HASH status 변경을 Lua로 함께 수행하므로,
     * 여기서 WAITING이면 rank도 함께 존재하는 일관된 스냅샷이어야 한다.
     */
    private static final DefaultRedisScript<String> READ_STATUS_SNAPSHOT_SCRIPT = new DefaultRedisScript<>("""
            local status = redis.call('HGET', KEYS[1], 'status')
            if not status then return 'N' end
            if status ~= 'WAITING' then return 'S:' .. status end
            local rank = redis.call('ZRANK', KEYS[2], ARGV[1])
            if not rank then return 'I' end
            return 'W:' .. rank .. ':' .. redis.call('ZCARD', KEYS[2])
            """, String.class);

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
        String result = redisTemplate.execute(
                CREATE_WAITING_SESSION_SCRIPT,
                List.of(QueueRedisKeys.sequence(concertId), QueueRedisKeys.session(uuid), waitingKey, indexKey,
                        QueueRedisKeys.waitingExpiration(concertId)),
                userId.toString(), concertId.toString(), createdAt.toString(), clientId, uuid.toString(),
                String.valueOf(createdAt.plusSeconds(queueProperties.waitingTtlSeconds()).toEpochMilli())
        );
        if (result == null || !result.startsWith("C:")) {
            throw new IllegalStateException("대기열 세션을 원자적으로 생성할 수 없습니다.");
        }
        String[] values = result.split(":");
        long position = Long.parseLong(values[1]) + 1;
        long totalWaiting = Long.parseLong(values[2]);
        return new QueueEnterResponse(uuid, position, totalWaiting, estimatedWaitSeconds(position),
                QueueSessionStatus.WAITING, false, true, clientId);
    }

    public void exit(Authentication authentication, QueueExitRequest request) {
        QueueSession currentSession = loadOwnedSession(authentication, request.uuid());
        deleteSession(currentSession);
    }

    private void deleteSession(QueueSession currentSession) {
        String uuidValue = currentSession.uuid().toString();

        redisTemplate.execute(DELETE_SESSION_SCRIPT,
                List.of(QueueRedisKeys.waiting(currentSession.concertId()), QueueRedisKeys.active(currentSession.concertId()),
                        QueueRedisKeys.waitingExpiration(currentSession.concertId()), QueueRedisKeys.readyExpiration(currentSession.concertId()),
                        QueueRedisKeys.session(currentSession.uuid()), QueueRedisKeys.userConcertSession(currentSession.userId(), currentSession.concertId())),
                uuidValue, "queue:token:");
    }

    public QueueStatusResponse getStatus(Authentication authentication, UUID uuid) {
        QueueSession session = loadOwnedSession(authentication, uuid);
        return readStatusSnapshot(session);
    }

    private QueueStatusResponse readStatusSnapshot(QueueSession session) {
        String snapshot = redisTemplate.execute(
                READ_STATUS_SNAPSHOT_SCRIPT,
                List.of(QueueRedisKeys.session(session.uuid()), QueueRedisKeys.waiting(session.concertId())),
                session.uuid().toString()
        );
        if (snapshot == null || snapshot.isBlank()) {
            throw new IllegalStateException("대기열 상태 스냅샷을 조회할 수 없습니다.");
        }

        if ("N".equals(snapshot)) {
            throw new EntityNotFoundException("대기열 세션을 찾을 수 없습니다.");
        }
        if (snapshot.startsWith("S:")) {
            QueueSessionStatus status = QueueSessionStatus.valueOf(snapshot.substring(2));
            return new QueueStatusResponse(session.uuid(), null, null, null, status);
        }
        if (!snapshot.startsWith("W:")) {
            // WAITING인데 ZSET에 없는 상태는 Lua 외부에서 자료구조를 변경한 데이터 불일치다.
            throw new IllegalStateException("WAITING 세션의 Redis 자료구조가 일치하지 않습니다.");
        }

        String[] values = snapshot.split(":");
        long position = Long.parseLong(values[1]) + 1;
        long totalWaiting = Long.parseLong(values[2]);
        return new QueueStatusResponse(
                session.uuid(),
                position,
                totalWaiting,
                estimatedWaitSeconds(position),
                QueueSessionStatus.WAITING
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
        // 기존 세션을 재사용하는 사이에도 scheduler가 READY로 전환할 수 있다.
        // status와 순번을 원자적으로 읽어 stale WAITING 응답이나 NPE를 막는다.
        QueueStatusResponse status = readStatusSnapshot(session);
        return new QueueEnterResponse(
                session.uuid(), status.position(), status.totalWaiting(), status.estimatedWaitSeconds(),
                status.status(), reused, owner, session.ownerClientId()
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
