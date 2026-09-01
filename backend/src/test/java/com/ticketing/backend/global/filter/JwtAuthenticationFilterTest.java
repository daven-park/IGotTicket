package com.ticketing.backend.global.filter;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.global.util.JwtUtil;
import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class JwtAuthenticationFilterTest {

    @Test
    @DisplayName("SSE timeout 후 ASYNC dispatch에서는 JWT 인증 필터를 다시 실행하지 않는다")
    void skipsAsyncDispatchAfterSseTimeout() {
        JwtAuthenticationFilter filter = new JwtAuthenticationFilter(
                mock(JwtUtil.class), mock(TokenRevocationService.class), new ObjectMapper()
        );

        assertThat(filter.shouldNotFilterAsyncDispatch()).isTrue();
    }

    @Test
    @DisplayName("JWT 폐기 조회 Redis timeout은 filter에서 fail-closed 503으로 반환한다")
    void returnsServiceUnavailableWhenRevocationLookupTimesOut() throws Exception {
        JwtUtil jwtUtil = mock(JwtUtil.class);
        TokenRevocationService tokenRevocationService = mock(TokenRevocationService.class);
        Claims claims = mock(Claims.class);
        JwtAuthenticationFilter filter = new JwtAuthenticationFilter(
                jwtUtil,
                tokenRevocationService,
                new ObjectMapper()
        );
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/api/bookings");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer access-token");
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain filterChain = new MockFilterChain();

        when(jwtUtil.parseIfValid("access-token")).thenReturn(Optional.of(claims));
        when(jwtUtil.isAccessToken(claims)).thenReturn(true);
        when(tokenRevocationService.isRevoked("access-token"))
                .thenThrow(new QueryTimeoutException("Redis command timed out"));

        filter.doFilter(request, response, filterChain);

        assertThat(response.getStatus()).isEqualTo(503);
        assertThat(response.getHeader(HttpHeaders.RETRY_AFTER)).isEqualTo("1");
        assertThat(response.getContentType()).startsWith("application/json");
        assertThat(response.getContentAsString()).contains(
                "인증 확인 시스템이 일시적으로 지연되고 있습니다."
        );
        assertThat(filterChain.getRequest()).isNull();
    }
}
