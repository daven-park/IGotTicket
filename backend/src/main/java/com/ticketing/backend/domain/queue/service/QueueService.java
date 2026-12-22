package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.real.service.RealRoomStateService;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.*;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.QueueEntryContendedException;
import com.ticketing.backend.global.exception.QueueAdmissionNotReadyException;
import com.ticketing.backend.global.exception.QueueSessionExpiredException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.observability.TicketingMetrics;
import com.ticketing.backend.global.observability.Phase7RequestDiagnostics;
import static com.ticketing.backend.global.observability.Phase7RequestDiagnostics.Event.*;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Map;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

@Service
public class QueueService {
    private static final int MAX_ENTRY_ATTEMPTS = 3;
    private static final DefaultRedisScript<String> CREATE_WAITING_SESSION_SCRIPT = new DefaultRedisScript<>("""
            local existing = redis.call('GET', KEYS[4])
            if existing then
                local existingSessionKey = ARGV[7] .. existing
                local existingUserId = redis.call('HGET', existingSessionKey, 'userId')
                local existingConcertId = redis.call('HGET', existingSessionKey, 'concertId')
                local existingStatus = redis.call('HGET', existingSessionKey, 'status')
                if existingUserId == ARGV[1] and existingConcertId == ARGV[2] and existingStatus and existingStatus ~= 'EXPIRED' then
                    return 'E:' .. existing
                end
                redis.call('DEL', KEYS[4])
            end
            local sequence = redis.call('INCR', KEYS[1])
            redis.call('HSET', KEYS[2], 'userId', ARGV[1], 'concertId', ARGV[2], 'status', 'WAITING', 'createdAt', ARGV[3], 'ownerClientId', ARGV[4])
            redis.call('ZADD', KEYS[3], sequence, ARGV[5])
            redis.call('SET', KEYS[4], ARGV[5])
            redis.call('ZADD', KEYS[5], ARGV[6], ARGV[5])
            local rank = redis.call('ZRANK', KEYS[3], ARGV[5])
            local total = redis.call('ZCARD', KEYS[3])
            if ARGV[8] == 'REAL' then
                redis.call('HSET', KEYS[2], 'kind', 'REAL', 'entryPosition', rank + 1, 'entryTotal', total)
            end
            return 'C:' .. rank .. ':' .. total
            """, String.class);

    private static final DefaultRedisScript<String> DELETE_SESSION_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('GET', KEYS[6]) ~= ARGV[1] then return 'N' end
            local token = redis.call('HGET', KEYS[5], 'admissionToken')
            if token and redis.call('EXISTS', 'queue:admission:claim:' .. token) == 1 then return 'C' end
            redis.call('ZREM', KEYS[1], ARGV[1])
            redis.call('SREM', KEYS[2], ARGV[1])
            redis.call('ZREM', KEYS[3], ARGV[1])
            redis.call('ZREM', KEYS[4], ARGV[1])
            if token then
                redis.call('DEL', ARGV[2] .. token)
                redis.call('DEL', 'queue:admission:claim:' .. token)
            end
            redis.call('DEL', KEYS[5])
            redis.call('DEL', KEYS[6])
            return 'O'
            """, String.class);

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
    private static final DefaultRedisScript<String> ISSUE_TOKEN_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('HGET', KEYS[1], 'userId') ~= ARGV[1] then return 'N' end
            if redis.call('HGET', KEYS[1], 'status') ~= 'READY' then return 'R' end
            if redis.call('HGET', KEYS[1], 'ownerClientId') ~= ARGV[2] then return 'F' end
            local oldToken = redis.call('HGET', KEYS[1], 'admissionToken')
            if oldToken then redis.call('DEL', ARGV[3] .. oldToken) end
            redis.call('SET', KEYS[2], ARGV[4], 'EX', tonumber(ARGV[6]))
            redis.call('HSET', KEYS[1], 'admissionToken', ARGV[5])
            return 'O'
            """, String.class);
    private static final DefaultRedisScript<String> TAKE_OVER_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('HGET', KEYS[1], 'userId') ~= ARGV[1] then return 'N' end
            local status = redis.call('HGET', KEYS[1], 'status')
            if not status then return 'N' end
            if status == 'EXPIRED' then return 'X' end
            local oldToken = redis.call('HGET', KEYS[1], 'admissionToken')
            if oldToken and redis.call('EXISTS', 'queue:admission:claim:' .. oldToken) == 1 then return 'C' end
            if oldToken then redis.call('DEL', ARGV[2] .. oldToken) end
            redis.call('HDEL', KEYS[1], 'admissionToken')
            redis.call('HSET', KEYS[1], 'ownerClientId', ARGV[3])
            return 'O'
            """, String.class);
    /**
     * 기존 세션을 제거하고 새 WAITING 세션을 만드는 교체를 하나의 Redis 명령으로 수행한다.
     * 삭제와 생성 사이에 다른 요청이 user-concert index를 빈 값으로 관찰하지 않게 한다.
     */
    private static final DefaultRedisScript<String> REPLACE_SESSION_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('GET', KEYS[6]) ~= ARGV[1] then return 'R' end
            if redis.call('HGET', KEYS[5], 'userId') ~= ARGV[2] then return 'R' end
            if redis.call('HGET', KEYS[5], 'concertId') ~= ARGV[3] then return 'R' end
            local oldToken = redis.call('HGET', KEYS[5], 'admissionToken')
            if oldToken and redis.call('EXISTS', 'queue:admission:claim:' .. oldToken) == 1 then return 'C' end
            redis.call('ZREM', KEYS[1], ARGV[1])
            redis.call('SREM', KEYS[2], ARGV[1])
            redis.call('ZREM', KEYS[3], ARGV[1])
            redis.call('ZREM', KEYS[4], ARGV[1])
            if oldToken then
                redis.call('DEL', ARGV[8] .. oldToken)
                redis.call('DEL', 'queue:admission:claim:' .. oldToken)
            end
            redis.call('DEL', KEYS[5])
            local sequence = redis.call('INCR', KEYS[7])
            redis.call('HSET', KEYS[8], 'userId', ARGV[2], 'concertId', ARGV[3], 'status', 'WAITING', 'createdAt', ARGV[5], 'ownerClientId', ARGV[4])
            redis.call('ZADD', KEYS[1], sequence, ARGV[6])
            redis.call('SET', KEYS[6], ARGV[6])
            redis.call('ZADD', KEYS[3], ARGV[7], ARGV[6])
            if ARGV[9] == 'REAL' then redis.call('HSET', KEYS[8], 'kind', 'REAL') end
            return 'C:' .. redis.call('ZRANK', KEYS[1], ARGV[6]) .. ':' .. redis.call('ZCARD', KEYS[1])
            """, String.class);

    private static final String ADMISSION_TOKEN_FIELD = "admissionToken";
    private static final String OWNER_CLIENT_ID_FIELD = "ownerClientId";

    private final StringRedisTemplate redisTemplate;
    private final ConcertRepository concertRepository;
    private final QueueProperties queueProperties;
    private final TicketingMetrics metrics;
    private final QueueLimits limits;
    private final RealRoomStateService realRooms;
    private final Clock clock;
    private final SecureRandom secureRandom = new SecureRandom();


    public QueueService(
            StringRedisTemplate redisTemplate, ConcertRepository concertRepository, QueueProperties queueProperties,
            TicketingMetrics metrics
    ) {
        this(redisTemplate, concertRepository, queueProperties, metrics,
                QueueLimits.defaults(queueProperties), null, Clock.systemUTC());
    }

    @Autowired
    public QueueService(
            StringRedisTemplate redisTemplate, ConcertRepository concertRepository, QueueProperties queueProperties,
            TicketingMetrics metrics, QueueLimits limits, RealRoomStateService realRooms,
            @Qualifier("realClock") Clock clock
    ) {
        this.redisTemplate = redisTemplate;
        this.concertRepository = concertRepository;
        this.queueProperties = queueProperties;
        this.metrics = metrics;
        this.limits = limits;
        this.realRooms = realRooms;
        this.clock = clock;
    }

    public QueueEnterResponse enter(Authentication authentication, QueueEnterRequest request) {
        Instant receivedAt = clock.instant();
        Long userId = authenticatedUserId(authentication);
        Concert concert = concertRepository.findById(request.concertId())
                .orElseThrow(() -> new EntityNotFoundException("콘서트를 찾을 수 없습니다."));
        Long concertId = concert.getId();
        ConcertKind kind = concert.getKind();
        QueueEnterResponse response = kind == ConcertKind.REAL
                ? realRooms.withOpenQueue(concertId, userId, receivedAt, room -> {
                    QueueEnterResponse entered = createWaitingSession(userId, concertId, request.clientId(), kind);
                    Long position = entered.position();
                    Long total = entered.totalWaiting();
                    Long estimate = entered.estimatedWaitSeconds();
                    if (entered.reused()) {
                        // Recover the first rank if Redis succeeded before the result was saved.
                        var counts = redisTemplate.opsForHash().multiGet(QueueRedisKeys.session(entered.uuid()),
                                List.of("entryPosition", "entryTotal"));
                        estimate = null;
                        if (counts.get(0) != null && counts.get(1) != null) {
                            position = Long.parseLong(counts.get(0).toString());
                            total = Long.parseLong(counts.get(1).toString());
                            estimate = limits.estimatedWaitSeconds(kind, position);
                        }
                    }
                    if (position != null) {
                        realRooms.recordQueueEntry(room, userId, Duration.between(room.getOpenAt(), receivedAt).toMillis(),
                                position, total, estimate);
                    }
                    return entered;
                })
                : createWaitingSession(userId, concertId, request.clientId(), kind);
        metrics.queueEnter(response.reused() ? "reused" : "created");
        return response;
    }

    /** Internal entry for a scheduled REAL bot, using a BOT user ID or a synthetic member ID. */
    public QueueEnterResponse enterBot(long memberId, long concertId) {
        QueueEnterResponse response = createWaitingSession(memberId, concertId, "real-bot", ConcertKind.REAL);
        metrics.queueEnter(response.reused() ? "reused" : "created");
        return response;
    }

    public QueueEnterResponse replace(Authentication authentication, QueueReplaceRequest request) {
        Instant receivedAt = clock.instant();
        ConcertKind kind = concertRepository.findById(request.concertId())
                .map(Concert::getKind).orElse(ConcertKind.NORMAL);
        if (kind == ConcertKind.REAL) {
            return realRooms.withOpenQueue(request.concertId(), authenticatedUserId(authentication), receivedAt,
                    room -> replaceSession(authentication, request, kind));
        }
        return replaceSession(authentication, request, kind);
    }

    private QueueEnterResponse replaceSession(Authentication authentication, QueueReplaceRequest request, ConcertKind kind) {
        QueueSession existingSession = loadOwnedSession(authentication, request.uuid());
        if (!existingSession.concertId().equals(request.concertId())) {
            throw new ForbiddenException("다른 콘서트의 대기열 세션은 교체할 수 없습니다.");
        }

        UUID replacementUuid = UUID.randomUUID();
        Instant createdAt = Instant.now();
        Long concertId = existingSession.concertId();
        String result = redisTemplate.execute(
                REPLACE_SESSION_SCRIPT,
                List.of(
                        QueueRedisKeys.waiting(concertId),
                        QueueRedisKeys.active(concertId),
                        QueueRedisKeys.waitingExpiration(concertId),
                        QueueRedisKeys.readyExpiration(concertId),
                        QueueRedisKeys.session(existingSession.uuid()),
                        QueueRedisKeys.userConcertSession(existingSession.userId(), concertId),
                        QueueRedisKeys.sequence(concertId),
                        QueueRedisKeys.session(replacementUuid)
                ),
                existingSession.uuid().toString(),
                existingSession.userId().toString(),
                concertId.toString(),
                request.clientId(),
                createdAt.toString(),
                replacementUuid.toString(),
                String.valueOf(createdAt.plusSeconds(queueProperties.waitingTtlSeconds()).toEpochMilli()),
                "queue:token:",
                kind.name()
        );
        if ("C".equals(result)) {
            throw new QueueAdmissionNotReadyException("예매 처리 중인 대기열 세션은 교체할 수 없습니다.");
        }
        QueueEnterResponse response = toCreatedWaitingResponse(result, replacementUuid, request.clientId(), kind);
        metrics.queueReplace();
        return response;
    }

    public QueueEnterResponse takeOver(Authentication authentication, QueueTakeoverRequest request) {
        QueueSession session = loadOwnedSession(authentication, request.uuid());
        String result = redisTemplate.execute(
                TAKE_OVER_SCRIPT,
                List.of(QueueRedisKeys.session(session.uuid())),
                session.userId().toString(), "queue:token:", request.clientId()
        );
        if ("X".equals(result)) {
            throw new QueueSessionExpiredException("만료된 대기열 세션입니다.");
        }
        if ("C".equals(result)) {
            throw new QueueAdmissionNotReadyException("예매 처리 중인 대기열 세션은 변경할 수 없습니다.");
        }
        if (!"O".equals(result)) {
            throw new EntityNotFoundException("대기열 세션을 찾을 수 없습니다.");
        }

        QueueEnterResponse response = toEnterResponse(session.withOwnerClientId(request.clientId()), true, true);
        metrics.queueTakeover();
        return response;
    }

    private QueueEnterResponse createWaitingSession(Long userId, Long concertId, String clientId, ConcertKind kind) {
        for (int attempt = 0; attempt < MAX_ENTRY_ATTEMPTS; attempt++) {
            UUID uuid = UUID.randomUUID();
            Instant createdAt = Instant.now();
            String result = redisTemplate.execute(
                    CREATE_WAITING_SESSION_SCRIPT,
                    List.of(QueueRedisKeys.sequence(concertId), QueueRedisKeys.session(uuid),
                            QueueRedisKeys.waiting(concertId), QueueRedisKeys.userConcertSession(userId, concertId),
                            QueueRedisKeys.waitingExpiration(concertId)),
                    userId.toString(), concertId.toString(), createdAt.toString(), clientId, uuid.toString(),
                    String.valueOf(createdAt.plusSeconds(queueProperties.waitingTtlSeconds()).toEpochMilli()),
                    "queue:session:",
                    kind.name()
            );
            if (result == null || !result.startsWith("E:")) {
                if (result == null || !result.startsWith("C:")) {
                    Phase7RequestDiagnostics.record(result == null ? MISSING_RESULT : UNEXPECTED_RESULT, attempt + 1);
                }
                QueueEnterResponse response = toCreatedWaitingResponse(result, uuid, clientId, kind);
                Phase7RequestDiagnostics.record(CREATED, attempt + 1);
                return response;
            }
            // Parse outside the retry path: a corrupt index is not evidence of a legal exit race.
            UUID existingUuid;
            try {
                existingUuid = UUID.fromString(result.substring(2));
            } catch (IllegalArgumentException invalidIndex) {
                Phase7RequestDiagnostics.record(CORRUPT_INDEX, attempt + 1);
                throw new IllegalStateException("대기열 세션을 원자적으로 생성할 수 없습니다.");
            }
            try {
                QueueEnterResponse existing = findExistingSession(userId, concertId, clientId, existingUuid, attempt + 1, kind);
                if (existing != null) {
                    Phase7RequestDiagnostics.record(REUSED, attempt + 1);
                    return existing;
                }
            } catch (EntityNotFoundException ignored) {
                // Exit can also occur after HASH reads, before the atomic status snapshot.
                Phase7RequestDiagnostics.record(STATUS_SNAPSHOT_MISSING, attempt + 1);
            }
            // Re-run the index-checking Lua; never delete a possibly newer session from Java.
            metrics.queueEntryContention("snapshot_unavailable");
        }
        metrics.queueEntryContention("retry_exhausted");
        Phase7RequestDiagnostics.record(RETRY_EXHAUSTED, MAX_ENTRY_ATTEMPTS);
        throw new QueueEntryContendedException();
    }

    private QueueEnterResponse toCreatedWaitingResponse(String result, UUID uuid, String clientId, ConcertKind kind) {
        if (result == null || !result.startsWith("C:")) {
            throw new IllegalStateException("대기열 세션을 원자적으로 생성할 수 없습니다.");
        }
        String[] values = result.split(":");
        long position = Long.parseLong(values[1]) + 1;
        long totalWaiting = Long.parseLong(values[2]);
        return new QueueEnterResponse(uuid, position, totalWaiting, limits.estimatedWaitSeconds(kind, position),
                QueueSessionStatus.WAITING, false, true, clientId);
    }

    public void exit(Authentication authentication, QueueExitRequest request) {
        QueueSession currentSession = loadOwnedSession(authentication, request.uuid());
        String result = deleteSession(currentSession);
        if ("C".equals(result)) {
            throw new QueueAdmissionNotReadyException("예매 처리 중인 대기열 세션은 종료할 수 없습니다.");
        }
        if (!"O".equals(result)) {
            throw new EntityNotFoundException("대기열 세션을 찾을 수 없습니다.");
        }
        metrics.queueExit();
    }

    private String deleteSession(QueueSession currentSession) {
        String uuidValue = currentSession.uuid().toString();

        return redisTemplate.execute(DELETE_SESSION_SCRIPT,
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
                limits.estimatedWaitSeconds(session.kind(), position),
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
        byte[] bytes = new byte[32];
        secureRandom.nextBytes(bytes);
        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);

        String result = redisTemplate.execute(
                ISSUE_TOKEN_SCRIPT,
                List.of(QueueRedisKeys.session(session.uuid()), QueueRedisKeys.token(token)),
                session.userId().toString(), session.ownerClientId(), "queue:token:", session.uuid().toString(), token,
                String.valueOf(queueProperties.tokenTtlSeconds())
        );
        if ("F".equals(result)) {
            throw new ForbiddenException("다른 탭에서 대기열 입장 권한을 사용 중입니다.");
        }
        if (!"O".equals(result)) {
            throw new QueueAdmissionNotReadyException("현재 입장 가능한 대기열 상태가 아닙니다.");
        }

        metrics.queueTokenIssued();
        Instant expiresAt = clock.instant().plusSeconds(queueProperties.tokenTtlSeconds());
        if (session.readyAt() != null) {
            Instant readyDeadline = Instant.parse(session.readyAt()).plusSeconds(queueProperties.readyTtlSeconds());
            if (readyDeadline.isBefore(expiresAt)) expiresAt = readyDeadline;
        }
        return new QueueTokenResponse(token, session.concertId(), expiresAt);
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
                Objects.toString(fields.get(OWNER_CLIENT_ID_FIELD), null),
                "REAL".equals(fields.get("kind")) ? ConcertKind.REAL : ConcertKind.NORMAL,
                Objects.toString(fields.get("readyAt"), null)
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

    private QueueEnterResponse findExistingSession(Long userId, Long concertId, String clientId, UUID uuid, int attempt, ConcertKind kind) {
        String sessionKey = QueueRedisKeys.session(uuid);
        Object storedUserId = redisTemplate.opsForHash().get(sessionKey, "userId");
        Object storedConcertId = redisTemplate.opsForHash().get(sessionKey, "concertId");
        Object storedStatus = redisTemplate.opsForHash().get(sessionKey, "status");

        if (!userId.toString().equals(storedUserId) || !concertId.toString().equals(storedConcertId)) {
            Phase7RequestDiagnostics.record(SESSION_UNAVAILABLE, attempt);
            return null;
        }

        QueueSessionStatus status;
        try {
            status = QueueSessionStatus.valueOf(Objects.toString(storedStatus));
        } catch (IllegalArgumentException e) {
            Phase7RequestDiagnostics.record(SESSION_INVALID, attempt);
            return null;
        }

        if (status == QueueSessionStatus.EXPIRED) {
            Phase7RequestDiagnostics.record(SESSION_EXPIRED, attempt);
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

        QueueSession session = new QueueSession(uuid, userId, concertId, status, ownerClientId, kind, null);
        if (status == QueueSessionStatus.WAITING
                && redisTemplate.opsForZSet().rank(QueueRedisKeys.waiting(concertId), uuid.toString()) == null) {
            Phase7RequestDiagnostics.record(WAITING_MEMBER_MISSING, attempt);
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
            UUID uuid, Long userId, Long concertId, QueueSessionStatus status, String ownerClientId, ConcertKind kind,
            String readyAt
    ) {
        private QueueSession withOwnerClientId(String clientId) {
            return new QueueSession(uuid, userId, concertId, status, clientId, kind, readyAt);
        }
    }
}
