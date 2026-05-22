package com.ticketing.backend.global.util;


import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.Objects;
import java.util.Optional;

@Component
public class JwtUtil {

    private static final int MIN_SECRET_BYTES = 32;
    private static final String TOKEN_TYPE = "type";
    private static final String ACCESS_TYPE = "access";
    private static final String REFRESH_TYPE = "refresh";
    private static final String EMAIL_CLAIM = "email";
    private static final String ROLE_CLAIM = "role";

    private final SecretKey signingKey;
    private final long accessTokenExpiry;
    private final long refreshTokenExpiry;

    public JwtUtil(@Value("${jwt.secret}") String secret,
                   @Value("${jwt.access-token-expiry}") long accessTokenExpiry,
                   @Value("${jwt.refresh-token-expiry}") long refreshTokenExpiry) {
        byte[] keyBytes = Objects.requireNonNull(secret, "jwt.secret is required")
                .getBytes(StandardCharsets.UTF_8);
        if (keyBytes.length < MIN_SECRET_BYTES) {
            throw new IllegalArgumentException(
                    "jwt.secret must be at least 32 bytes. current=" + keyBytes.length + " bytes"
            );
        }

        this.signingKey = Keys.hmacShaKeyFor(keyBytes);
        this.accessTokenExpiry = accessTokenExpiry;
        this.refreshTokenExpiry = refreshTokenExpiry;
    }

    public String createAccessToken(Long userId, String email, String role) {
        return createToken(userId, email, role, ACCESS_TYPE, accessTokenExpiry);
    }

    public String createRefreshToken(Long userId) {
        return createRefreshTokenOnly(userId);
    }

    public boolean isValidToken(String token) {
        return parseIfValid(token).isPresent();
    }

    public boolean isAccessToken(String token) {
        return parseIfValid(token)
                .map(this::isAccessToken)
                .orElse(false);
    }

    public boolean isRefreshToken(String token) {
        return parseIfValid(token)
                .map(this::isRefreshToken)
                .orElse(false);
    }

    public Long getUserId(String token) {
        return parseIfValid(token)
                .map(this::getUserId)
                .orElseThrow(() -> new IllegalArgumentException("invalid token"));
    }

    public String getEmail(String token) {
        return parseIfValid(token)
                .map(this::getEmail)
                .orElseThrow(() -> new IllegalArgumentException("invalid token"));
    }

    public String getRole(String token) {
        return parseIfValid(token)
                .map(this::getRole)
                .orElseThrow(() -> new IllegalArgumentException("invalid token"));
    }

    public Optional<Claims> parseIfValid(String token) {
        if (token == null || token.isBlank()) {
            return Optional.empty();
        }

        try {
            return Optional.of(parseClaims(token));
        } catch (JwtException | IllegalArgumentException e) {
            return Optional.empty();
        }
    }

    public boolean isAccessToken(Claims claims) {
        return ACCESS_TYPE.equals(claims.get(TOKEN_TYPE, String.class));
    }

    public boolean isRefreshToken(Claims claims) {
        return REFRESH_TYPE.equals(claims.get(TOKEN_TYPE, String.class));
    }

    public Long getUserId(Claims claims) {
        return Long.valueOf(claims.getSubject());
    }

    public String getEmail(Claims claims) {
        return claims.get(EMAIL_CLAIM, String.class);
    }

    public String getRole(Claims claims) {
        return claims.get(ROLE_CLAIM, String.class);
    }

    private String createRefreshTokenOnly(Long userId) {
        Objects.requireNonNull(userId, "userId is required");

        Date now = new Date();
        Date expiration = new Date(now.getTime() + refreshTokenExpiry);

        return Jwts.builder()
                .subject(String.valueOf(userId))
                .claim(TOKEN_TYPE, REFRESH_TYPE)
                .issuedAt(now)
                .expiration(expiration)
                .signWith(signingKey)
                .compact();
    }

    private String createToken(Long userId, String email, String role, String type, long expiry) {
        Objects.requireNonNull(userId, "userId is required");
        Objects.requireNonNull(email, "email is required");
        Objects.requireNonNull(role, "role is required");

        Date now = new Date();
        Date expiration = new Date(now.getTime() + expiry);

        return Jwts.builder()
                .subject(String.valueOf(userId))
                .claim(EMAIL_CLAIM, email)
                .claim(ROLE_CLAIM, role)
                .claim(TOKEN_TYPE, type)
                .issuedAt(now)
                .expiration(expiration)
                .signWith(signingKey)
                .compact();
    }

    private Claims parseClaims(String token) {
        return Jwts.parser()
                .verifyWith(signingKey)
                .build()
                .parseSignedClaims(token)
                .getPayload();
    }
}
