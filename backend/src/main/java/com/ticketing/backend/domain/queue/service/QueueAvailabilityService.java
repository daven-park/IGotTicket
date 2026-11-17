package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.global.observability.TicketingMetrics;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
@RequiredArgsConstructor
public class QueueAvailabilityService {
    /** active와 waiting을 같은 Redis 실행 단위에서 읽어 혼합 시점의 응답을 피한다. */
    private static final DefaultRedisScript<String> QUEUE_COUNTS_SNAPSHOT_SCRIPT = new DefaultRedisScript<>("""
            return redis.call('SCARD', KEYS[1]) .. ':' .. redis.call('ZCARD', KEYS[2])
            """, String.class);

    private final StringRedisTemplate redisTemplate;
    private final QueueProperties queueProperties;
    private final ConcertRepository concertRepository;
    private final TicketingMetrics metrics;

    public boolean isQueueRequired(Long concertId) {
        concertRepository.findById(concertId)
                .orElseThrow(() -> new EntityNotFoundException("콘서트를 찾을 수 없습니다."));

        String snapshot = redisTemplate.execute(
                QUEUE_COUNTS_SNAPSHOT_SCRIPT,
                List.of(QueueRedisKeys.active(concertId), QueueRedisKeys.waiting(concertId))
        );
        if (snapshot == null || !snapshot.matches("\\d+:\\d+")) {
            throw new IllegalStateException("대기열 수 스냅샷을 조회할 수 없습니다.");
        }
        String[] counts = snapshot.split(":");
        long currentActive = Long.parseLong(counts[0]);
        long currentWaiting = Long.parseLong(counts[1]);
        long estimatedWait = currentWaiting == 0
                ? 0
                : (currentWaiting + queueProperties.admitRatePerSecond() - 1)
                / queueProperties.admitRatePerSecond();
        metrics.updateQueueSnapshot(concertId, currentActive, currentWaiting, estimatedWait);

        return currentActive >= queueProperties.maxConcurrent() || currentWaiting > 0;
    }
}
