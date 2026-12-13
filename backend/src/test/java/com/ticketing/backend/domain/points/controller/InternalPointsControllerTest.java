package com.ticketing.backend.domain.points.controller;

import com.ticketing.backend.domain.points.PointsTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-PT-04")
class InternalPointsControllerTest extends PointsTestSupport {

    private static final String SECRET = UUID.randomUUID().toString();

    @DynamicPropertySource
    static void enableBridge(DynamicPropertyRegistry properties) {
        properties.add("practice.bridge.enabled", () -> "true");
        properties.add("practice.bridge.secret", () -> SECRET);
    }

    @Test
    @DisplayName("grants a challenge result once through the internal bridge")
    void grantsChallengeOnce() throws Exception {
        long user = createUser("bridge-grant@example.test");

        for (int attempt = 0; attempt < 2; attempt++) {
            mvc.perform(grant(user).header("X-Practice-Service", SECRET))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.pointsGranted").value(40));
        }

        assertThat(amounts(user)).containsExactly(40);
        assertThat(db.queryForList("SELECT source_key FROM point_ledger WHERE user_id = ?", String.class, user))
                .containsExactly("challenge:71");
    }

    @Test
    @DisplayName("returns the first grant for a repeated submission id")
    void returnsFirstGrantForRepeatedSubmissionId() throws Exception {
        long user = createUser("bridge-retry@example.test");
        UUID submissionId = UUID.randomUUID();
        insertGrant(user, 290, "CHALLENGE", "challenge:70", MIDNIGHT.minusSeconds(1));

        mvc.perform(grant(user).header("X-Practice-Service", SECRET)
                        .content("""
                                {"userId":%d,"resultId":71,"reachedRound":4,"submissionId":"%s"}
                                """.formatted(user, submissionId)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(10));

        time(MIDNIGHT);
        mvc.perform(grant(user).header("X-Practice-Service", SECRET)
                        .content("""
                                {"userId":%d,"resultId":72,"reachedRound":5,"submissionId":"%s"}
                                """.formatted(user, submissionId)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(10));

        assertThat(amounts(user)).containsExactly(290, 10);
        assertThat(db.queryForList("SELECT source_key FROM point_ledger WHERE user_id = ? ORDER BY id", String.class, user))
                .containsExactly("challenge:70", "challenge:" + user + ":" + submissionId);
    }

    @Test
    @DisplayName("rejects internal grants without the bridge secret")
    void rejectsWithoutBridgeAuthentication() throws Exception {
        long user = createUser("bridge-denied@example.test");

        mvc.perform(grant(user)).andExpect(status().isForbidden());
        mvc.perform(grant(user).content("{")).andExpect(status().isForbidden());
        mvc.perform(grant(user).header("X-Practice-Service", UUID.randomUUID().toString()))
                .andExpect(status().isForbidden());
        mvc.perform(grant(user).secure(false).header("X-Practice-Service", SECRET))
                .andExpect(status().isForbidden());
        mvc.perform(grant(user).with(request -> {
            request.removeAttribute("jakarta.servlet.request.ssl_session_id");
            return request;
        })
                .header("X-Practice-Service", SECRET)).andExpect(status().isForbidden());

        assertThat(amounts(user)).isEmpty();
    }

    @Test
    @DisplayName("rejects an invalid challenge round from the bridge")
    void rejectsInvalidRound() throws Exception {
        long user = createUser("bridge-invalid@example.test");

        mvc.perform(grant(user).header("X-Practice-Service", SECRET)
                .content("""
                        {"userId":%d,"resultId":71,"reachedRound":10001}
                        """.formatted(user))).andExpect(status().isBadRequest());

        assertThat(amounts(user)).isEmpty();
    }

    private MockHttpServletRequestBuilder grant(long user) {
        return post("/internal/points/challenge").secure(true)
                .requestAttr("jakarta.servlet.request.ssl_session_id", "synthetic")
                .contentType("application/json")
                .content("""
                        {"userId":%d,"resultId":71,"reachedRound":4}
                        """.formatted(user));
    }
}
