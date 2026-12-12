package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Component
@RequiredArgsConstructor
class RealRetentionQueueCleanup {

    private final StringRedisTemplate redis;

    void deleteConcertKeys(Long concertId) {
        String waiting = QueueRedisKeys.waiting(concertId);
        String active = QueueRedisKeys.active(concertId);
        String waitingExpiration = QueueRedisKeys.waitingExpiration(concertId);
        String readyExpiration = QueueRedisKeys.readyExpiration(concertId);
        var concertKeys = new ArrayList<>(List.of(waiting, active, waitingExpiration, readyExpiration,
                QueueRedisKeys.sequence(concertId), QueueRedisKeys.admissionRateWindow(concertId)));

        Set<String> sessionIds = new HashSet<>(redis.opsForSet().members(active));
        for (String zset : List.of(waiting, waitingExpiration, readyExpiration)) {
            sessionIds.addAll(redis.opsForZSet().range(zset, 0, -1));
        }
        var indexScan = ScanOptions.scanOptions().match("queue:{" + concertId + "}:user:*:session").count(500).build();
        try (var indexes = redis.scan(indexScan)) {
            while (indexes.hasNext()) {
                String key = indexes.next();
                String sessionId = redis.opsForValue().get(key);
                if (sessionId != null) {
                    sessionIds.add(sessionId);
                }
                concertKeys.add(key);
            }
        }

        for (String sessionId : sessionIds) {
            deleteSessionKeys(concertId, QueueRedisKeys.session(UUID.fromString(sessionId)));
        }
        redis.unlink(concertKeys);
    }

    private void deleteSessionKeys(Long concertId, String sessionKey) {
        Map<String, String> session = redis.<String, String>opsForHash().entries(sessionKey);
        if (!concertId.toString().equals(session.get("concertId"))) {
            return;
        }
        String token = session.get("admissionToken");
        if (token != null) {
            redis.unlink(List.of(QueueRedisKeys.token(token), QueueRedisKeys.admissionClaim(token)));
        }
        redis.unlink(sessionKey);
    }
}
