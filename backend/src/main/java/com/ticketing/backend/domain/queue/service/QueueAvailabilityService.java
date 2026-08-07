package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class QueueAvailabilityService {

    private final StringRedisTemplate redisTemplate;
    private final QueueProperties queueProperties;
    private final ConcertRepository concertRepository;

    public boolean isQueueRequired(Long concertId) {
        concertRepository.findById(concertId)
                .orElseThrow(() -> new EntityNotFoundException("콘서트를 찾을 수 없습니다."));

        Long activeCount = redisTemplate.opsForSet().size(QueueRedisKeys.active(concertId));
        Long waitingCount = redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concertId));

        long currentActive = activeCount != null ? activeCount : 0;
        long currentWaiting = waitingCount != null ? waitingCount : 0;

        return currentActive >= queueProperties.maxConcurrent() || currentWaiting > 0;
    }
}
