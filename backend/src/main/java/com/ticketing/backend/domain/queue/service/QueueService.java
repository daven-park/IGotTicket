package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueEnterResponse;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

@Service
public class QueueService {

    private final StringRedisTemplate redisTemplate;
    private final ConcertRepository concertRepository;
    private final QueueProperties queueProperties;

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

}
