package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.domain.practice.dto.PracticePointsStatus;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeSubmissionLimitException;
import com.ticketing.backend.domain.practice.service.PracticeSubmissionConflictException;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.global.config.JacksonConfig;
import com.ticketing.backend.global.config.WebSecurityConfig;
import com.ticketing.backend.global.filter.JwtAuthenticationFilter;
import com.ticketing.backend.global.filter.QueueAdmissionFilter;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.security.RestAuthenticationEntryPoint;
import com.ticketing.backend.global.security.RestAccessDeniedHandler;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.web.method.annotation.AuthenticationPrincipalArgumentResolver;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import java.util.stream.Stream;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(controllers = PracticeController.class, properties = "cors.allowed-origins=http://localhost")
@Import({WebSecurityConfig.class, JacksonConfig.class, JwtAuthenticationFilter.class, QueueAdmissionFilter.class,
        RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
@DisplayName("PRAC-BE-01 결과 제출 HTTP 계약")
class PracticeResultControllerTest {
    private static final String VALID = "{\"mode\":\"practice\",\"siteId\":\"basic\",\"venueId\":\"kspo-dome\",\"reachedRound\":1,\"totalMs\":1000}";
    private static final String QUICK_CLICK = "{\"mode\":\"quick-click\",\"siteId\":\"%s\",\"venueId\":%s,\"reachedRound\":%s,\"totalMs\":%s}";
    @Autowired MockMvc mvc;
    @MockitoBean PracticeService service;
    @MockitoBean PracticeQueryService queries;
    @MockitoBean JwtUtil jwtUtil;
    @MockitoBean TokenRevocationService revocations;
    @MockitoBean QueueAdmissionService admissions;

    @Test
    @DisplayName("익명 제출은 401이며 서비스와 예매 대기열을 호출하지 않는다")
    void anonymousCannotSubmit() throws Exception {
        mvc.perform(post("/api/practice/results").contentType(MediaType.APPLICATION_JSON).content(VALID))
                .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.success").value(false));
        verifyNoInteractions(service, admissions);
    }

    @Test
    @DisplayName("인증 principal의 id로 저장하고 201 공통 응답을 반환한다")
    void authenticatedSubmitUsesPrincipal() throws Exception {
        when(service.submit(eq(42L), any())).thenReturn(new PracticeResultResponse(12L, true, 0));
        mvc.perform(post("/api/practice/results").with(user(principal())).contentType(MediaType.APPLICATION_JSON).content(VALID))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.id").value(12)).andExpect(jsonPath("$.data.bestUpdated").value(true));
        verify(service).submit(42L, new PracticeResultRequest("practice", "basic", "kspo-dome", 1, 1000L));
        verifyNoInteractions(admissions);
    }

    @Test
    @DisplayName("챌린지 null 공연장과 최대 허용값을 수락한다")
    void challengeAndUpperBoundary() throws Exception {
        String body = "{\"mode\":\"challenge\",\"siteId\":\"yes24\",\"venueId\":null,\"reachedRound\":10000,\"totalMs\":86400000}";
        when(service.submit(eq(42L), any())).thenReturn(new PracticeResultResponse(13L, false, 0));
        mvc.perform(post("/api/practice/results").with(user(principal())).contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isCreated());
        verify(service).submit(42L, new PracticeResultRequest("challenge", "yes24", null, 10000, 86400000L));
    }

    @ParameterizedTest
    @ValueSource(longs = {0, 120000})
    @DisplayName("UIR-CLICK-04 accepts both quick-click time boundaries")
    void acceptsQuickClickTimeBoundaries(long totalMs) throws Exception {
        when(service.submit(eq(42L), any())).thenReturn(new PracticeResultResponse(14L, true, 0));
        mvc.perform(post("/api/practice/results").with(user(principal())).contentType(MediaType.APPLICATION_JSON)
                        .content(QUICK_CLICK.formatted("basic", "null", 0, totalMs)))
                .andExpect(status().isCreated());
        verify(service).submit(42L, new PracticeResultRequest("quick-click", "basic", null, 0, totalMs));
    }

    @ParameterizedTest
    @CsvSource({
            "nol, null, 0, 1000",
            "basic, \"kspo-dome\", 0, 1000",
            "basic, null, 1, 1000",
            "basic, null, -1, 1000",
            "basic, null, null, 1000",
            "basic, null, 0, -1",
            "basic, null, 0, 120001",
            "basic, null, 0, null"
    })
    @DisplayName("UIR-CLICK-04 rejects an invalid quick-click record with 400")
    void rejectsInvalidQuickClick(String siteId, String venueId, String round, String totalMs) throws Exception {
        mvc.perform(post("/api/practice/results").with(user(principal())).contentType(MediaType.APPLICATION_JSON)
                        .content(QUICK_CLICK.formatted(siteId, venueId, round, totalMs)))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        verifyNoInteractions(service);
    }

    @ParameterizedTest
    @MethodSource("invalidBodies")
    @DisplayName("누락·음수·상한 초과·잘못된 허용값과 모드/공연장 조합은 저장 전 400이다")
    void rejectsInvalidSubmission(String body) throws Exception {
        mvc.perform(post("/api/practice/results").with(user(principal())).contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        verifyNoInteractions(service);
    }

    static Stream<String> invalidBodies() {
        return Stream.of("{}", VALID.replace("\"practice\"", "\"unknown\""), VALID.replace("\"basic\"", "\"unknown\""),
                VALID.replace("\"kspo-dome\"", "\"unknown\""), VALID.replace("\"kspo-dome\"", "null"),
                VALID.replace("\"practice\"", "\"challenge\""),
                VALID.replace("\"reachedRound\":1", "\"reachedRound\":0"),
                VALID.replace("\"reachedRound\":1", "\"reachedRound\":-1"),
                VALID.replace("\"reachedRound\":1", "\"reachedRound\":10001"),
                VALID.replace("\"reachedRound\":1", "\"reachedRound\":null"),
                VALID.replace("\"totalMs\":1000", "\"totalMs\":0"),
                VALID.replace("\"totalMs\":1000", "\"totalMs\":-1"),
                VALID.replace("\"totalMs\":1000", "\"totalMs\":86400001"),
                VALID.replace("\"totalMs\":1000", "\"totalMs\":null"),
                VALID.replace("\"reachedRound\":1", "\"reachedRound\":2147483648"),
                VALID.replace("\"totalMs\":1000", "\"totalMs\":9223372036854775808"), "{broken");
    }

    @Test
    @DisplayName("제출 제한은 429·Retry-After 공통 실패 응답이다")
    void rateLimitResponse() throws Exception {
        when(service.submit(eq(42L), any())).thenThrow(new PracticeSubmissionLimitException());
        mvc.perform(post("/api/practice/results").with(user(principal())).contentType(MediaType.APPLICATION_JSON).content(VALID))
                .andExpect(status().isTooManyRequests()).andExpect(header().string("Retry-After", "60"))
                .andExpect(jsonPath("$.success").value(false));
    }

    @Test
    @DisplayName("GCTX-05 returnsPrivateSettlementStatesAndSubmissionConflict")
    void returnsPrivateSettlementStatesAndSubmissionConflict() throws Exception {
        String path = "/api/practice/results";
        mvc.perform(get(path).param("resultId", "72")).andExpect(status().isUnauthorized());
        mvc.perform(get(path).with(user(principal())).param("resultId", "72"))
                .andExpect(status().isNotFound()).andExpect(header().string("Cache-Control", "no-store"));
        when(service.challengePoints(42L, 72L)).thenReturn(Optional.of(PracticePointsStatus.fromAmount(null)),
                Optional.of(PracticePointsStatus.fromAmount(0)));
        mvc.perform(get(path).with(user(principal())).param("resultId", "72"))
                .andExpect(status().isOk()).andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(jsonPath("$.data.pointsStatus").value("PENDING"))
                .andExpect(jsonPath("$.data.pointsGranted").doesNotExist());
        mvc.perform(get(path).with(user(principal())).param("resultId", "72"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.pointsGranted").value(0));

        when(service.submit(eq(42L), any())).thenThrow(new PracticeSubmissionConflictException());
        mvc.perform(post(path).with(user(principal())).contentType(MediaType.APPLICATION_JSON).content(VALID))
                .andExpect(status().isConflict());
    }

    private AuthenticatedUser principal() {
        return AuthenticatedUser.fromClaims(42L, "practice@example.test", "USER");
    }
}

class PracticeResultControllerPersonalRankingTest extends PracticePostgresTestSupport {
    @Autowired PracticeBestRepository bests;
    @Autowired JdbcTemplate jdbc;

    @Test
    @DisplayName("UIR-MK-21 returns my rank outside the limit and no personalized rank to guests")
    void personalRankOutsideLimit() throws Exception {
        var now = Instant.parse("2026-12-16T01:00:00Z");
        for (long id : new long[]{41, 42}) {
            jdbc.update("""
                    INSERT INTO practice_best (user_id, mode, site_id, venue_id, reached_round, total_ms, updated_at)
                    VALUES (?, 'practice', 'basic', 'kspo-dome', 5, 1000, '2026-12-16 00:00:00')
                    """, id);
        }
        var practiceQueries = new PracticeQueryService(bests, ids -> Map.of(41L, "같은 닉네임", 42L, "같은 닉네임"),
                Clock.fixed(now, ZoneOffset.UTC));
        var endpoint = MockMvcBuilders.standaloneSetup(new PracticeController(mock(PracticeService.class), practiceQueries))
                .setCustomArgumentResolvers(new AuthenticationPrincipalArgumentResolver())
                .build();
        var ranking = get("/api/practice/ranking").param("mode", "practice").param("siteId", "basic")
                .param("venueId", "kspo-dome").param("period", "DAILY").param("limit", "1");
        var principal = AuthenticatedUser.fromClaims(42L, "practice@example.test", "USER");
        try {
            SecurityContextHolder.getContext().setAuthentication(
                    UsernamePasswordAuthenticationToken.authenticated(principal, null, principal.getAuthorities()));
            endpoint.perform(ranking).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.items.length()").value(1))
                    .andExpect(jsonPath("$.data.items[0].rank").value(1))
                    .andExpect(jsonPath("$.data.me.rank").value(2))
                    .andExpect(header().string("Cache-Control", "no-store"))
                    .andExpect(header().string("Vary", "Authorization"))
                    .andExpect(jsonPath("$.data.me.nickname").value("같은 닉네임"))
                    .andExpect(jsonPath("$.data.me.reachedRound").value(5))
                    .andExpect(jsonPath("$.data.me.totalMs").value(1000))
                    .andExpect(jsonPath("$.data.me.userId").doesNotHaveJsonPath())
                    .andExpect(jsonPath("$.data.items[0].userId").doesNotHaveJsonPath());
        } finally {
            SecurityContextHolder.clearContext();
        }
        endpoint.perform(ranking).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.me").doesNotExist())
                .andExpect(jsonPath("$.data.items[0].rank").value(1))
                .andExpect(jsonPath("$.data.items[0].nickname").value("같은 닉네임"));
    }
}
