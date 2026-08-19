package com.ticketing.backend.global.filter;

import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

class JwtAuthenticationFilterTest {

    @Test
    @DisplayName("SSE 완료 후 ASYNC dispatch에서도 JWT 인증 필터를 다시 실행한다")
    void filtersAsyncDispatchForSseAuthentication() {
        JwtAuthenticationFilter filter = new JwtAuthenticationFilter(
                mock(JwtUtil.class), mock(TokenRevocationService.class)
        );

        assertThat(filter.shouldNotFilterAsyncDispatch()).isFalse();
    }
}
