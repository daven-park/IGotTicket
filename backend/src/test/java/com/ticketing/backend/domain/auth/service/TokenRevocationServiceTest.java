package com.ticketing.backend.domain.auth.service;

import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;
import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class TokenRevocationServiceTest {
    @Mock StringRedisTemplate redis;
    @Mock ValueOperations<String, String> values;
    JwtUtil jwt;
    TokenRevocationService service;

    @BeforeEach
    void setUp() {
        jwt = new JwtUtil(UUID.randomUUID().toString(), 120_000, 240_000);
        service = new TokenRevocationService(redis, jwt);
    }

    @Test
    void revokeStoresOnlyDigestKeyWithRemainingTokenTtl() throws Exception {
        String token = jwt.createAccessToken(7L, "member@example.test", "USER");
        when(redis.opsForValue()).thenReturn(values);
        service.revoke(token);
        ArgumentCaptor<Duration> ttl = ArgumentCaptor.forClass(Duration.class);
        verify(values).set(eq(key(token)), eq("1"), ttl.capture());
        assertThat(ttl.getValue()).isPositive().isLessThanOrEqualTo(Duration.ofMinutes(2));
        assertThat(key(token)).doesNotContain(token);
    }

    @Test
    void revokeRejectsInvalidAndExpiredTokenWithoutRedisWrite() {
        String secret = UUID.randomUUID().toString();
        JwtUtil expired = new JwtUtil(secret, -60_000, -60_000);
        TokenRevocationService sameKeyService = new TokenRevocationService(redis, new JwtUtil(secret, 120_000, 240_000));
        assertThatThrownBy(() -> service.revoke(UUID.randomUUID().toString())).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> sameKeyService.revoke(expired.createRefreshToken(7L))).isInstanceOf(IllegalArgumentException.class);
        verifyNoInteractions(redis, values);
    }

    @Test
    void isRevokedLooksUpDigestAndTreatsFalseOrNullAsNotRevoked() throws Exception {
        String token = jwt.createRefreshToken(7L);
        when(redis.hasKey(key(token))).thenReturn(true, false, null);
        assertThat(service.isRevoked(token)).isTrue();
        assertThat(service.isRevoked(token)).isFalse();
        assertThat(service.isRevoked(token)).isFalse();
        verify(redis, times(3)).hasKey(key(token));
        verifyNoInteractions(values);
    }

    @Test
    void revokeAndLookupPropagateRedisFailureInsteadOfPretendingSuccess() {
        String token = jwt.createRefreshToken(7L);
        when(redis.opsForValue()).thenReturn(values);
        doThrow(new QueryTimeoutException("test datastore timeout")).when(values)
                .set(anyString(), eq("1"), any(Duration.class));
        when(redis.hasKey(anyString())).thenThrow(new QueryTimeoutException("test datastore timeout"));
        assertThatThrownBy(() -> service.revoke(token)).isInstanceOf(QueryTimeoutException.class);
        assertThatThrownBy(() -> service.isRevoked(token)).isInstanceOf(QueryTimeoutException.class);
    }

    private String key(String token) throws Exception {
        return "auth:revoked:" + HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.UTF_8)));
    }
}
