package com.ticketing.backend.domain.practice;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.repository.PracticeResultRepository;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// SpringBootTest + MockMvc/실제 보안 필터 + PostgreSQL/Redis는 공통 support에서 상속한다.
class PracticeIntegrationTest extends IntegrationTestSupport {
    @Autowired private MockMvc mvc;
    @Autowired private ObjectMapper mapper;
    @Autowired private JwtUtil jwt;
    @Autowired private UserRepository users;
    @Autowired private PracticeResultRepository results;
    @Autowired private PracticeBestRepository bests;
    @Autowired private JdbcTemplate jdbc;

    @BeforeEach
    @AfterEach
    void cleanPracticeData() {
        // 게임 테이블은 users FK가 없으므로 공통 support의 CASCADE로 정리되지 않는다.
        jdbc.execute("TRUNCATE TABLE practice_result, practice_best RESTART IDENTITY");
    }

    @Test
    @DisplayName("PRAC-BE-03 인증 사용자의 제출은 개별 기록과 최고 기록을 저장한다")
    void submit_authenticatedUser_persistsResultAndBest() throws Exception {
        // Given
        User owner = user("첫기록");

        // When
        String response = submit(owner, practice(4, 9000)).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(true))
                .andReturn().getResponse().getContentAsString();

        // Then
        long id = mapper.readTree(response).path("data").path("id").asLong();
        var saved = results.findById(id).orElseThrow();
        assertThat(saved.getUserId()).isEqualTo(owner.getId());
        assertThat(saved.getMode()).isEqualTo("practice");
        assertThat(saved.getSiteId()).isEqualTo("basic");
        assertThat(saved.getVenueId()).isEqualTo("kspo-dome");
        assertThat(saved.getReachedRound()).isEqualTo(4);
        assertThat(saved.getTotalMs()).isEqualTo(9000);
        assertThat(results.count()).isEqualTo(1);
        assertBest(owner, 4, 9000);
    }

    @Test
    @DisplayName("PRAC-BE-03 높은 라운드와 빠른 동률만 최고 기록을 갱신하고 모든 제출을 보존한다")
    void submit_betterAndWorseRecords_updatesOnlyBetterBest() throws Exception {
        // Given
        User owner = user("재도전");
        submit(owner, practice(3, 5000)).andExpect(status().isCreated());
        Long bestId = best(owner).getId();

        // When / Then: 라운드가 높으면 시간이 느려도 갱신한다.
        submit(owner, practice(4, 12000)).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(true));
        assertBest(owner, 4, 12000);
        submit(owner, practice(4, 8000)).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(true));
        assertBest(owner, 4, 8000);
        submit(owner, practice(3, 1000)).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(false));
        submit(owner, practice(4, 9000)).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(false));
        submit(owner, practice(4, 8000)).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(false));
        assertBest(owner, 4, 8000);
        assertThat(best(owner).getId()).isEqualTo(bestId);
        assertThat(results.count()).isEqualTo(6);
    }

    @Test
    @DisplayName("PRAC-BE-03 공개 랭킹은 비로그인에게 라운드 내림차순과 시간 오름차순으로 닉네임을 반환한다")
    void ranking_anonymousUser_returnsOrderedNicknames() throws Exception {
        // Given: 제출 순서와 기대 순위를 다르게 만든다.
        User lower = user("낮은라운드");
        User slower = user("느린동률");
        User faster = user("빠른동률");
        submit(lower, practice(3, 1000)).andExpect(status().isCreated());
        submit(slower, practice(4, 9000)).andExpect(status().isCreated());
        submit(faster, practice(4, 6000)).andExpect(status().isCreated());
        submit(faster, practice(2, 500)).andExpect(status().isCreated());
        submit(user("다른공연장"), new PracticeResultRequest("practice", "basic", "olympic-hall", 9, 1000L))
                .andExpect(status().isCreated());

        // When / Then
        mvc.perform(get("/api/practice/ranking").param("mode", "practice")
                        .param("siteId", "basic").param("venueId", "kspo-dome"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items.length()").value(3))
                .andExpect(jsonPath("$.data.items[0].rank").value(1))
                .andExpect(jsonPath("$.data.items[0].nickname").value("빠른동률"))
                .andExpect(jsonPath("$.data.items[0].reachedRound").value(4))
                .andExpect(jsonPath("$.data.items[0].totalMs").value(6000))
                .andExpect(jsonPath("$.data.items[1].rank").value(2))
                .andExpect(jsonPath("$.data.items[1].nickname").value("느린동률"))
                .andExpect(jsonPath("$.data.items[1].reachedRound").value(4))
                .andExpect(jsonPath("$.data.items[1].totalMs").value(9000))
                .andExpect(jsonPath("$.data.items[2].rank").value(3))
                .andExpect(jsonPath("$.data.items[2].nickname").value("낮은라운드"))
                .andExpect(jsonPath("$.data.items[2].reachedRound").value(3));
    }

    @Test
    @DisplayName("PRAC-BE-03 인증 내 기록은 다른 사용자를 제외하고 본인의 최고 기록만 반환한다")
    void myRecords_authenticatedUser_returnsOnlyOwnBest() throws Exception {
        // Given
        User owner = user("내기록");
        submit(owner, practice(3, 9000)).andExpect(status().isCreated());
        submit(owner, practice(4, 12000)).andExpect(status().isCreated());
        submit(owner, practice(2, 1000)).andExpect(status().isCreated());
        submit(user("다른사용자"), new PracticeResultRequest("practice", "melon", "olympic-hall", 9, 1000L))
                .andExpect(status().isCreated());

        // When / Then
        mvc.perform(get("/api/practice/records/me").header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data['practice:basic:kspo-dome'].round").value(4))
                .andExpect(jsonPath("$.data['practice:basic:kspo-dome'].totalMs").value(12000))
                .andExpect(jsonPath("$.data['practice:melon:olympic-hall']").doesNotExist());
    }

    @Test
    @DisplayName("PRAC-BE-03 비로그인의 제출과 내 기록 조회는 401이며 저장하지 않는다")
    void protectedEndpoints_anonymousUser_returnsUnauthorized() throws Exception {
        // Given
        String body = mapper.writeValueAsString(practice(4, 9000));

        // When / Then
        mvc.perform(post("/api/practice/results").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isUnauthorized());
        mvc.perform(get("/api/practice/records/me")).andExpect(status().isUnauthorized());
        assertThat(results.count()).isZero();
        assertThat(bests.count()).isZero();
    }

    @ParameterizedTest
    @CsvSource({"0, 1000", "10001, 1000", "1, 0", "1, 86400001"})
    @DisplayName("PRAC-BE-03 라운드와 시간 범위를 벗어난 제출은 400이며 저장하지 않는다")
    void submit_outOfRange_returnsBadRequestWithoutWrites(int round, long totalMs) throws Exception {
        // Given
        User owner = user("경계검증");

        // When / Then
        submit(owner, practice(round, totalMs)).andExpect(status().isBadRequest());
        assertThat(results.count()).isZero();
        assertThat(bests.count()).isZero();
    }

    @Test
    @DisplayName("PRAC-BE-03 60초 안의 11번째 제출은 429이며 최고 기록을 바꾸지 않고 다른 사용자는 허용한다")
    void submit_rateLimitExceeded_returnsTooManyRequestsWithoutWrites() throws Exception {
        // Given
        User owner = user("제한대상");
        for (int count = 0; count < 10; count++) {
            submit(owner, practice(3, 9000)).andExpect(status().isCreated());
        }

        // When / Then
        submit(owner, practice(9, 1000)).andExpect(status().isTooManyRequests())
                .andExpect(header().string(HttpHeaders.RETRY_AFTER, "60"));
        assertThat(results.count()).isEqualTo(10);
        assertBest(owner, 3, 9000);
        submit(user("제한없음"), practice(9, 1000)).andExpect(status().isCreated());
        assertThat(results.count()).isEqualTo(11);
    }

    @Test
    @DisplayName("PRAC-BE-03 공연장 없는 챌린지 제출은 저장되고 챌린지 공개 랭킹과 내 기록에 반영된다")
    void challenge_nullVenue_persistsAndAppearsInRanking() throws Exception {
        // Given
        User owner = user("챌린저");
        PracticeResultRequest request = new PracticeResultRequest("challenge", "basic", null, 7, 15000L);

        // When
        submit(owner, request).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.bestUpdated").value(true));

        // Then
        var saved = results.findAll().getFirst();
        assertThat(saved.getMode()).isEqualTo("challenge");
        assertThat(saved.getVenueId()).isNull();
        var best = bests.findByUserIdAndModeAndSiteIdAndVenueId(owner.getId(), "challenge", "basic", null).orElseThrow();
        assertThat(best.getVenueId()).isNull();
        assertThat(best.getReachedRound()).isEqualTo(7);
        mvc.perform(get("/api/practice/ranking").param("mode", "challenge").param("siteId", "basic"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items.length()").value(1))
                .andExpect(jsonPath("$.data.items[0].nickname").value("챌린저"))
                .andExpect(jsonPath("$.data.items[0].reachedRound").value(7))
                .andExpect(jsonPath("$.data.items[0].totalMs").value(15000));
        mvc.perform(get("/api/practice/records/me").header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data['challenge:basic:all'].round").value(7))
                .andExpect(jsonPath("$.data['challenge:basic:all'].totalMs").value(15000));
    }

    private User user(String nickname) {
        return users.save(User.builder().email("practice-" + UUID.randomUUID() + "@example.invalid")
                .password(UUID.randomUUID().toString()).name(nickname).build());
    }

    private String bearer(User user) {
        return "Bearer " + jwt.createAccessToken(user.getId(), user.getEmail(), user.getRole().name());
    }

    private PracticeResultRequest practice(int round, long totalMs) {
        return new PracticeResultRequest("practice", "basic", "kspo-dome", round, totalMs);
    }

    private ResultActions submit(User user, PracticeResultRequest request) throws Exception {
        return mvc.perform(post("/api/practice/results").header(HttpHeaders.AUTHORIZATION, bearer(user))
                .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(request)));
    }

    private PracticeBest best(User user) {
        return bests.findByUserIdAndModeAndSiteIdAndVenueId(user.getId(), "practice", "basic", "kspo-dome").orElseThrow();
    }

    private void assertBest(User user, int round, long totalMs) {
        PracticeBest best = best(user);
        assertThat(best.getReachedRound()).isEqualTo(round);
        assertThat(best.getTotalMs()).isEqualTo(totalMs);
        assertThat(bests.findAllByUserId(user.getId())).hasSize(1);
    }
}
