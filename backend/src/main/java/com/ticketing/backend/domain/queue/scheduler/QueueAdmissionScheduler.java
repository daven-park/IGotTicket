package com.ticketing.backend.domain.queue.scheduler;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Set;
import java.util.UUID;

@Component
@RequiredArgsConstructor
public class QueueAdmissionScheduler {
    private final QueueProperties queueProperties;
    private final ConcertRepository concertRepository;
    private final StringRedisTemplate redisTemplate;
    private final QueueSseEmitterRegistry queueSseEmitterRegistry;

    // TODO(Phase 5): Lua script 또는 분산 락으로 WAITING → READY 전환을 원자화한다.
    // TODO(Phase 4): 브라우저 강제 종료/네트워크 단절에도 슬롯이 남지 않도록
    // WAITING·READY 세션을 EXPIRED로 전환하고 Redis 자료구조를 정리하는 만료 정책을 추가한다.

    @Scheduled(fixedDelayString = "${queue.scheduler-delay-ms}")
    public void admitWaitingSessions() {
        List<Concert> concerts = concertRepository.findAll();

        for (Concert concert : concerts) {
            String waitingKey = QueueRedisKeys.waiting(concert.getId());
            String activeKey = QueueRedisKeys.active(concert.getId());

            Long activeCount = redisTemplate.opsForSet().size(activeKey);
            long availableSlots = queueProperties.maxConcurrent() - (activeCount != null ? activeCount : 0);
            if (availableSlots <= 0) {
                continue;
            }

            long admitCount = Math.min(queueProperties.admitRatePerSecond(), availableSlots);
            Set<String> waitingUuids = redisTemplate.opsForZSet().range(waitingKey, 0, admitCount - 1);
            if (waitingUuids == null || waitingUuids.isEmpty()) {
                continue;
            }

            for (String uuidValue : waitingUuids) {
                UUID sessionUuid;
                try {
                    sessionUuid = UUID.fromString(uuidValue);
                } catch (IllegalArgumentException e) {
                    // 수정: 잘못된 member는 대기열에서 제거해 다음 Scheduler 실행을 막지 않게 한다.
                    redisTemplate.opsForZSet().remove(waitingKey, uuidValue);
                    continue;
                }

                Long removed = redisTemplate.opsForZSet().remove(waitingKey, uuidValue);
                if (!Long.valueOf(1L).equals(removed)) {
                    continue;
                }

                String sessionKey = QueueRedisKeys.session(sessionUuid);
                if (!Boolean.TRUE.equals(redisTemplate.hasKey(sessionKey))) {
                    // 수정: 세션 HASH가 이미 exit으로 삭제됐다면 active SET에 넣지 않는다.
                    continue;
                }

                redisTemplate.opsForSet().add(activeKey, uuidValue);
                // 수정: 상태의 기준은 session HASH이므로 enum name을 문자열로 저장한다.
                redisTemplate.opsForHash().put(
                        sessionKey,
                        "status",
                        QueueSessionStatus.READY.name()
                );
                // 수정: 상태 갱신 뒤 READY 이벤트를 보내고, 단말 상태이므로 연결을 종료한다.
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
                queueSseEmitterRegistry.complete(sessionUuid);
            }
        }
    }
}
