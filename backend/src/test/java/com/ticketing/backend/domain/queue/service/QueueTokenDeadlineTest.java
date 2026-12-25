package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.global.observability.TicketingMetrics;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.data.redis.core.HashOperations;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class QueueTokenDeadlineTest {
    @ParameterizedTest(name = "UIR-REAL-12 READY at {0}, token TTL {1}s, expiration {2}")
    @CsvSource({
            "2026-12-12T00:00:00Z, 300, 2026-12-12T00:05:00Z",
            "2026-12-12T00:00:00Z, 60, 2026-12-12T00:02:00Z",
            ", 300, 2026-12-12T00:06:00Z"
    })
    void returnsEarlierDeadline(String readyAt, long tokenTtl, String expected) {
        UUID uuid = UUID.randomUUID();
        var redis = mock(StringRedisTemplate.class);
        @SuppressWarnings("unchecked")
        HashOperations<String, Object, Object> hashes = mock(HashOperations.class);
        when(redis.opsForHash()).thenReturn(hashes);
        Map<Object, Object> session = new HashMap<>(Map.of(
                "userId", "1", "concertId", "71", "status", "READY", "ownerClientId", "owner"));
        if (readyAt != null) session.put("readyAt", readyAt);
        when(hashes.entries(QueueRedisKeys.session(uuid))).thenReturn(session);
        when(redis.execute(org.mockito.ArgumentMatchers.<RedisScript<String>>any(), anyList(), any(Object[].class)))
                .thenReturn("O");

        var properties = new QueueProperties(50, 5, tokenTtl, 1000, 5000, 900, 300, 60);
        var clock = Clock.fixed(Instant.parse("2026-12-12T00:01:00Z"), ZoneId.of("Asia/Seoul"));
        var service = new QueueService(redis, null, properties, mock(TicketingMetrics.class),
                QueueLimits.defaults(properties), null, clock);
        var user = AuthenticatedUser.fromClaims(1L, "booking@example.com", "USER");
        var auth = UsernamePasswordAuthenticationToken.authenticated(user, null, user.getAuthorities());

        assertThat(service.issueToken(auth, uuid, "owner").expiresAt().toString()).isEqualTo(expected);
    }
}
