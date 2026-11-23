package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.dto.PracticeRankingResponse;
import com.ticketing.backend.domain.practice.dto.PracticeRankingEntry;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.global.config.JacksonConfig;
import com.ticketing.backend.global.config.WebSecurityConfig;
import com.ticketing.backend.global.filter.JwtAuthenticationFilter;
import com.ticketing.backend.global.filter.QueueAdmissionFilter;
import com.ticketing.backend.global.security.RestAuthenticationEntryPoint;
import com.ticketing.backend.global.security.RestAccessDeniedHandler;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import java.time.Instant;
import java.util.List;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(controllers = PracticeController.class, properties = "cors.allowed-origins=http://localhost")
@Import({WebSecurityConfig.class, JacksonConfig.class, JwtAuthenticationFilter.class, QueueAdmissionFilter.class,
        RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
@DisplayName("PRAC-15 공개 랭킹 HTTP 계약")
class PracticeRankingControllerTest {
    private static final String URL = "/api/practice/ranking";
    @Autowired MockMvc mvc;
    @MockitoBean PracticeService submissions;
    @MockitoBean PracticeQueryService queries;
    @MockitoBean JwtUtil jwtUtil;
    @MockitoBean TokenRevocationService revocations;
    @MockitoBean QueueAdmissionService admissions;

    @Test
    @DisplayName("익명으로 순위·표시명과 generatedAt을 조회한다")
    void publicRankingKeepsOrderAndGeneratedAt() throws Exception {
        var timestamp = Instant.parse("2026-11-24T00:00:00Z");
        when(queries.getRanking(any())).thenReturn(new PracticeRankingResponse("practice", "basic", "kspo-dome", "ALL",
                timestamp, List.of(new PracticeRankingEntry(1, "첫째", 5, 20000L), new PracticeRankingEntry(2, "둘째", 4, 10000L))));
        mvc.perform(get(URL).param("mode", "practice").param("siteId", "basic").param("venueId", "kspo-dome"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.generatedAt").value(timestamp.toString()))
                .andExpect(jsonPath("$.data.items[0].nickname").value("첫째"))
                .andExpect(jsonPath("$.data.items[0].rank").value(1))
                .andExpect(jsonPath("$.data.items[1].reachedRound").value(4));
        verify(queries).getRanking(new PracticeRankingQuery("practice", "basic", "kspo-dome", "ALL", 10));
        verifyNoInteractions(submissions, admissions, revocations);
    }

    @Test
    @DisplayName("챌린지는 null 공연장과 기간·상위 N을 전달한다")
    void challengeParameters() throws Exception {
        when(queries.getRanking(any())).thenReturn(new PracticeRankingResponse("challenge", "nol", null, "WEEKLY", Instant.now(), List.of()));
        mvc.perform(get(URL).param("mode", "challenge").param("siteId", "nol").param("period", "WEEKLY").param("limit", "50"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.items").isEmpty());
        verify(queries).getRanking(new PracticeRankingQuery("challenge", "nol", null, "WEEKLY", 50));
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "?mode=unknown&siteId=basic", "?mode=practice&siteId=unknown&venueId=kspo-dome",
            "?mode=practice&siteId=basic", "?mode=practice&siteId=basic&venueId=unknown",
            "?mode=challenge&siteId=basic&venueId=kspo-dome", "?mode=challenge&siteId=basic&period=MONTHLY",
            "?mode=challenge&siteId=basic&limit=0", "?mode=challenge&siteId=basic&limit=51",
            "?mode=challenge&siteId=basic&limit=abc", "?mode=challenge&siteId=basic&limit=2147483648",
            "?siteId=basic", "?mode=challenge"
    })
    @DisplayName("잘못된 그룹·기간·N과 필수 파라미터 누락은 400이다")
    void invalidParameters(String query) throws Exception {
        mvc.perform(get(URL + query)).andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        verifyNoInteractions(queries);
    }
}
