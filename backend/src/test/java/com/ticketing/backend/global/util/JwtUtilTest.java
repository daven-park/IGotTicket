package com.ticketing.backend.global.util;

import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.assertj.core.api.Assertions.*;

class JwtUtilTest {
    private final String secret = UUID.randomUUID().toString();
    private final JwtUtil jwt = new JwtUtil(secret, 60_000, 120_000);

    @Test
    void accessTokenPreservesIdentityRoleAndTokenKind() {
        String token = jwt.createAccessToken(7L, "member@example.test", "ADMIN");
        assertThat(jwt.isValidToken(token)).isTrue();
        assertThat(jwt.isAccessToken(token)).isTrue();
        assertThat(jwt.isRefreshToken(token)).isFalse();
        assertThat(jwt.getUserId(token)).isEqualTo(7L);
        assertThat(jwt.getEmail(token)).isEqualTo("member@example.test");
        assertThat(jwt.getRole(token)).isEqualTo("ADMIN");
        Claims claims = jwt.parseIfValid(token).orElseThrow();
        assertThat(jwt.isAccessToken(claims)).isTrue();
        assertThat(jwt.isRefreshToken(claims)).isFalse();
        assertThat(claims.getExpiration().getTime() - claims.getIssuedAt().getTime()).isEqualTo(60_000);
    }

    @Test
    void refreshTokenHasUserAndExpiryWithoutAccessClaims() {
        String token = jwt.createRefreshToken(7L);
        assertThat(jwt.isRefreshToken(token)).isTrue();
        assertThat(jwt.isAccessToken(token)).isFalse();
        assertThat(jwt.getUserId(token)).isEqualTo(7L);
        Claims claims = jwt.parseIfValid(token).orElseThrow();
        assertThat(claims).doesNotContainKeys("email", "role");
        assertThat(claims.getExpiration().getTime() - claims.getIssuedAt().getTime()).isEqualTo(120_000);
    }

    @Test
    void rejectsMissingBlankAndMalformedTokensWithoutThrowing() {
        for (String token : new String[]{null, "", " ", UUID.randomUUID().toString(), "a.b.c"}) {
            assertThat(jwt.parseIfValid(token)).isEmpty();
            assertThat(jwt.isValidToken(token)).isFalse();
            assertThat(jwt.isAccessToken(token)).isFalse();
            assertThat(jwt.isRefreshToken(token)).isFalse();
        }
    }

    @Test
    void rejectsExpiredAccessAndRefreshTokensSignedBySameKey() {
        JwtUtil expired = new JwtUtil(secret, -60_000, -120_000);
        assertThat(jwt.parseIfValid(expired.createAccessToken(7L, "member@example.test", "USER"))).isEmpty();
        assertThat(jwt.parseIfValid(expired.createRefreshToken(7L))).isEmpty();
    }

    @Test
    void rejectsTokensSignedWithDifferentKeyOrAlteredPayload() {
        JwtUtil other = new JwtUtil(UUID.randomUUID().toString(), 60_000, 120_000);
        assertThat(jwt.parseIfValid(other.createRefreshToken(7L))).isEmpty();
        String[] segments = jwt.createAccessToken(7L, "member@example.test", "USER").split("\\.");
        String alteredPayload = java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(
                "{\"sub\":\"8\",\"type\":\"access\"}".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        assertThat(jwt.parseIfValid(segments[0] + "." + alteredPayload + "." + segments[2])).isEmpty();
    }

    @Test
    void stringClaimGettersRejectInvalidToken() {
        String invalid = UUID.randomUUID().toString();
        assertThatThrownBy(() -> jwt.getUserId(invalid)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> jwt.getEmail(invalid)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> jwt.getRole(invalid)).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void constructorRejectsMissingOrShortSigningKey() {
        assertThatThrownBy(() -> new JwtUtil(null, 1, 1)).isInstanceOf(NullPointerException.class);
        assertThatThrownBy(() -> new JwtUtil(UUID.randomUUID().toString().substring(0, 31), 1, 1))
                .isInstanceOf(IllegalArgumentException.class);
        assertThatCode(() -> new JwtUtil(UUID.randomUUID().toString().substring(0, 32), 1, 1))
                .doesNotThrowAnyException();
    }

    @Test
    void tokenCreationRejectsMissingRequiredIdentityFields() {
        assertThatThrownBy(() -> jwt.createRefreshToken(null)).isInstanceOf(NullPointerException.class);
        assertThatThrownBy(() -> jwt.createAccessToken(null, "member@example.test", "USER")).isInstanceOf(NullPointerException.class);
        assertThatThrownBy(() -> jwt.createAccessToken(7L, null, "USER")).isInstanceOf(NullPointerException.class);
        assertThatThrownBy(() -> jwt.createAccessToken(7L, "member@example.test", null)).isInstanceOf(NullPointerException.class);
    }
}
