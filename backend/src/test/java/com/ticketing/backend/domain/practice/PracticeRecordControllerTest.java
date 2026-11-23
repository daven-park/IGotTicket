package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.domain.practice.dto.PracticeRecordResponse;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeService;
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
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import java.util.Map;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(controllers = PracticeController.class, properties = "cors.allowed-origins=http://localhost")
@Import({WebSecurityConfig.class, JacksonConfig.class, JwtAuthenticationFilter.class, QueueAdmissionFilter.class,
        RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
@DisplayName("PRAC-16 내 최고 기록 HTTP 계약")
class PracticeRecordControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean PracticeService submissions;
    @MockitoBean PracticeQueryService queries;
    @MockitoBean JwtUtil jwtUtil;
    @MockitoBean TokenRevocationService revocations;
    @MockitoBean QueueAdmissionService admissions;

    @Test
    @DisplayName("익명 내 기록 조회는 401이다")
    void anonymousIsUnauthorized() throws Exception {
        mvc.perform(get("/api/practice/records/me")).andExpect(status().isUnauthorized());
        verifyNoInteractions(queries);
    }

    @Test
    @DisplayName("principal 사용자만 조회하며 모드/사이트/공연장 키를 반환한다")
    void returnsAuthenticatedUsersRecords() throws Exception {
        when(queries.getMyRecords(42L)).thenReturn(Map.of(
                "practice:basic:kspo-dome", new PracticeRecordResponse(4, 12000L),
                "challenge:nol:all", new PracticeRecordResponse(6, 24000L)));
        mvc.perform(get("/api/practice/records/me").param("userId", "99")
                        .with(user(AuthenticatedUser.fromClaims(42L, "practice@example.test", "USER"))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data['practice:basic:kspo-dome'].round").value(4))
                .andExpect(jsonPath("$.data['challenge:nol:all'].totalMs").value(24000));
        verify(queries).getMyRecords(42L);
        verifyNoMoreInteractions(queries);
    }

    @Test
    @DisplayName("기록이 없으면 빈 객체를 반환한다")
    void noRecordsReturnsEmptyObject() throws Exception {
        when(queries.getMyRecords(42L)).thenReturn(Map.of());
        mvc.perform(get("/api/practice/records/me")
                        .with(user(AuthenticatedUser.fromClaims(42L, "practice@example.test", "USER"))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data").isEmpty());
    }
}
