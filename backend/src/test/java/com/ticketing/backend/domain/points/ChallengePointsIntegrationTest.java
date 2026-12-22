package com.ticketing.backend.domain.points;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.ResultActions;

import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-PT-02, UIR-PT-04")
class ChallengePointsIntegrationTest extends PointsTestSupport {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    @Test
    @DisplayName("GCTX-02 keepsDirectCoreChallengeSynchronousWithSubmissionId")
    void keepsDirectCoreChallengeSynchronousWithSubmissionId() throws Exception {
        long user = createUser("core-legacy-challenge@example.test");
        UUID submission = UUID.randomUUID();
        mvc.perform(as(post("/api/practice/results"), user).contentType("application/json")
                .content("""
                        {"mode":"challenge","siteId":"basic","reachedRound":2,"totalMs":1000,"submissionId":"%s"}
                        """.formatted(submission))).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.pointsGranted").value(20))
                .andExpect(jsonPath("$.data.pointsStatus").doesNotExist());
        mvc.perform(as(get("/api/practice/results").param("resultId", "1"), user))
                .andExpect(status().isNotFound());
        assertThat(amounts(user)).containsExactly(20);
    }

    @Test
    @DisplayName("UIR-PT-02 grants ten points per reached round for each saved challenge result")
    void grantsEachSavedChallengeResult() throws Exception {
        long user = createUser("challenge@example.test");
        var first = saved(user, 4);
        var second = saved(user, 3);
        assertThat(first.path("pointsGranted").asInt(-1)).isEqualTo(40);
        assertThat(second.path("pointsGranted").asInt(-1)).isEqualTo(30);
        assertThat(second.path("bestUpdated").asBoolean()).isFalse();
        assertThat(db.queryForList("SELECT source_key FROM point_ledger ORDER BY id", String.class))
                .containsExactly("challenge:core:" + user + ":" + first.path("id").asLong(),
                        "challenge:core:" + user + ":" + second.path("id").asLong());
    }

    @Test
    @DisplayName("UIR-PT-02 partially grants up to 300 and resets the cap at KST midnight")
    void capsAndResetsAtMidnight() throws Exception {
        long user = createUser("challenge@example.test");
        assertThat(points(user, 29)).isEqualTo(290);
        assertThat(points(user, 3)).isEqualTo(10);
        assertThat(points(user, 3)).isZero();
        time(MIDNIGHT);
        assertThat(points(user, 3)).isEqualTo(30);
        assertThat(amounts(user)).containsExactly(290, 10, 30);
    }

    @Test
    @DisplayName("UIR-PT-02 returns zero for non-challenge submissions")
    void ignoresOtherModes() throws Exception {
        long user = createUser("practice@example.test");
        submit(user, "practice", "\"kspo-dome\"", 4).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.pointsGranted").value(0));
        submit(user, "quick-click", "null", 0).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.pointsGranted").value(0));
        assertThat(amounts(user)).isEmpty();
    }

    @Test
    @DisplayName("UIR-PT-04 rolls back a challenge result with its grant and pays once on retry")
    void rollsBackResultAndBestOnGrantFailure() throws Exception {
        long user = createUser("retry@example.test");
        rejectGrants("CHALLENGE");
        try {
            submit(user, "challenge", "null", 4).andExpect(status().isInternalServerError());
            assertThat(db.queryForObject("SELECT count(*) FROM practice_result", Integer.class)).isZero();
            assertThat(db.queryForObject("SELECT count(*) FROM practice_best", Integer.class)).isZero();
            assertThat(amounts(user)).isEmpty();
        } finally {
            allowGrants();
        }
        assertThat(points(user, 4)).isEqualTo(40);
        assertThat(amounts(user)).containsExactly(40);
        assertThat(db.queryForObject("SELECT count(*) FROM practice_result", Integer.class)).isEqualTo(1);
    }

    @Test
    @DisplayName("UIR-PT-04 enforces the challenge cap across concurrent submissions")
    void serializesChallengeCap() throws Exception {
        long user = createUser("concurrent@example.test");
        List<Integer> grants = concurrently(List.of(() -> points(user, 20), () -> points(user, 20)));
        assertThat(grants).containsExactlyInAnyOrder(200, 100);
        assertThat(amounts(user)).containsExactly(200, 100);
    }

    private int points(long user, int reached) throws Exception {
        return saved(user, reached).path("pointsGranted").asInt(-1);
    }

    private JsonNode saved(long user, int reached) throws Exception {
        return MAPPER.readTree(submit(user, "challenge", "null", reached).andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString()).path("data");
    }

    private ResultActions submit(long user, String mode, String venue, int reached) throws Exception {
        return mvc.perform(as(post("/api/practice/results"), user).contentType("application/json")
                .content("""
                        {"mode":"%s","siteId":"basic","venueId":%s,"reachedRound":%d,"totalMs":1000}
                        """.formatted(mode, venue, reached)));
    }
}
