package com.ticketing.backend.domain.points.controller;

import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.points.PointsTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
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

    @Autowired PointsService points;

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
                .containsExactly("challenge:game:" + user + ":71");
    }

    @Test
    @DisplayName("scopes new legacy grants to the source service and user")
    void scopesNewLegacyGrants() throws Exception {
        long first = createUser("legacy-core@example.test");
        long second = createUser("legacy-game@example.test");
        assertThat(points.grantChallenge(first, 71, 3, null)).isEqualTo(30);

        for (long user : new long[] {first, second}) {
            mvc.perform(grant(user).header("X-Practice-Service", SECRET))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.pointsGranted").value(40));
        }
        assertThat(points.grantChallenge(first, 71, 5, null)).isEqualTo(30);
        assertThat(amounts(first)).containsExactly(30, 40);
        assertThat(amounts(second)).containsExactly(40);
    }

    @Test
    @DisplayName("reuses an existing legacy grant only for its original user")
    void reusesOriginalUsersLegacyGrant() throws Exception {
        long owner = createUser("legacy-owner@example.test");
        long other = createUser("legacy-other@example.test");
        insertGrant(owner, 20, "CHALLENGE", "challenge:71", MIDNIGHT.minusSeconds(1));
        time(MIDNIGHT);

        mvc.perform(grant(owner).header("X-Practice-Service", SECRET))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(20));
        mvc.perform(grant(other).header("X-Practice-Service", SECRET))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(40));
        assertThat(amounts(owner)).containsExactly(20);
        assertThat(amounts(other)).containsExactly(40);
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

    @Test
    @DisplayName("GCTX-03 replaysZeroAcrossKstMidnight")
    void replaysZeroAcrossKstMidnight() throws Exception {
        long user = createUser("bridge-zero@example.test");
        UUID key = UUID.randomUUID();
        insertGrant(user, 300, "CHALLENGE", "fixture:cap", MIDNIGHT.minusSeconds(1));
        mvc.perform(settlement(user, key, 71, 4)).andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(0));
        time(MIDNIGHT);
        mvc.perform(settlement(user, key, 71, 4)).andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(0));
        mvc.perform(grant(user).header("X-Practice-Service", SECRET).content("""
                        {"userId":%d,"resultId":72,"reachedRound":4,"submissionId":"%s"}
                        """.formatted(user, key))).andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(0));
        assertThat(amounts(user)).containsExactly(300);
        assertThat(db.queryForList("SELECT amount FROM challenge_grant_receipt WHERE user_id = ? AND submission_id = ?",
                Integer.class, user, key)).containsExactly(0);
    }

    @Test
    @DisplayName("GCTX-03 rejectsChangedGrantInputForSameSubmissionId")
    void rejectsChangedGrantInputForSameSubmissionId() throws Exception {
        long user = createUser("bridge-conflict@example.test");
        UUID key = UUID.randomUUID();
        mvc.perform(settlement(user, key, 71, 4)).andExpect(status().isOk());
        mvc.perform(settlement(user, key, 72, 4)).andExpect(status().isConflict());
        mvc.perform(settlement(user, key, 71, 5)).andExpect(status().isConflict());
        assertThat(amounts(user)).containsExactly(40);
    }

    @Test
    @DisplayName("GCTX-03 reusesLegacyPositiveGrantForSameSubmissionId")
    void reusesLegacyPositiveGrantForSameSubmissionId() throws Exception {
        long user = createUser("bridge-existing@example.test");
        UUID key = UUID.randomUUID();
        insertGrant(user, 20, "CHALLENGE", "challenge:" + user + ":" + key, MIDNIGHT.minusSeconds(1));
        mvc.perform(settlement(user, key, 72, 4)).andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(20));
        assertThat(amounts(user)).containsExactly(20);
    }

    @Test
    @DisplayName("GCTX-03 commitsReceiptAndLedgerTogether")
    void commitsReceiptAndLedgerTogether() throws Exception {
        long user = createUser("bridge-atomic@example.test");
        UUID key = UUID.randomUUID();
        db.execute("ALTER TABLE challenge_grant_receipt ADD CONSTRAINT test_reject_receipt CHECK (amount < 0) NOT VALID");
        try {
            mvc.perform(settlement(user, key, 71, 4)).andExpect(status().isInternalServerError());
            assertThat(amounts(user)).isEmpty();
        } finally {
            db.execute("ALTER TABLE challenge_grant_receipt DROP CONSTRAINT test_reject_receipt");
        }
        mvc.perform(settlement(user, key, 71, 4)).andExpect(status().isOk())
                .andExpect(jsonPath("$.pointsGranted").value(40));
        assertThat(amounts(user)).containsExactly(40);
    }

    @Test
    @DisplayName("GCTX-03 requires bridge authentication and an id on the settlement contract")
    void requiresAuthenticationAndIdForSettlement() throws Exception {
        long user = createUser("bridge-new-auth@example.test");
        mvc.perform(settlement(user, UUID.randomUUID(), 71, 4).with(request -> {
                    request.removeHeader("X-Practice-Service");
                    return request;
                }))
                .andExpect(status().isForbidden());
        mvc.perform(settlement(user, null, 71, 4)).andExpect(status().isBadRequest());
        assertThat(amounts(user)).isEmpty();
    }

    private MockHttpServletRequestBuilder settlement(long user, UUID key, long resultId, int round) {
        return post("/internal/practice/challenge-grants").secure(true)
                .requestAttr("jakarta.servlet.request.ssl_session_id", "synthetic")
                .header("X-Practice-Service", SECRET)
                .contentType("application/json")
                .content("""
                        {"userId":%d,"resultId":%d,"reachedRound":%d,"submissionId":%s}
                        """.formatted(user, resultId, round, key == null ? "null" : "\"" + key + "\""));
    }
}
