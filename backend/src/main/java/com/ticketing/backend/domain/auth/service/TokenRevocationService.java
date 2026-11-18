package com.ticketing.backend.domain.auth.service;

import com.ticketing.backend.global.util.JwtUtil;
import io.jsonwebtoken.Claims;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.Clock;
import java.time.Instant;

@Service
public class TokenRevocationService {

    private static final String REVOKED_TOKEN_PREFIX = "auth:revoked:";

    private final StringRedisTemplate redisTemplate;
    private final JwtUtil jwtUtil;
    private final Clock clock;

    @Autowired
    public TokenRevocationService(StringRedisTemplate redisTemplate, JwtUtil jwtUtil) {
        this(redisTemplate, jwtUtil, Clock.systemUTC());
    }

    TokenRevocationService(StringRedisTemplate redisTemplate, JwtUtil jwtUtil, Clock clock) {
        this.redisTemplate = redisTemplate;
        this.jwtUtil = jwtUtil;
        this.clock = clock;
    }


    public void revoke(String token) {
        Claims claims = jwtUtil.parseIfValid(token)
                .orElseThrow(() -> new IllegalArgumentException("유효하지 않은 토큰입니다."));
        Duration remainingTtl = Duration.between(Instant.now(clock), claims.getExpiration().toInstant());

        if (!remainingTtl.isNegative() && !remainingTtl.isZero()) {
            redisTemplate.opsForValue().set(revokedTokenKey(token), "1", remainingTtl);
        }
    }

    public boolean isRevoked(String token) {
        return Boolean.TRUE.equals(redisTemplate.hasKey(revokedTokenKey(token)));
    }

    private String revokedTokenKey(String token) {
        return REVOKED_TOKEN_PREFIX + sha256(token);
    }

    private String sha256(String value) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return java.util.HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 algorithm is unavailable", e);
        }
    }
}
