package com.ticketing.backend.global.filter;

import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

class JwtAuthenticationFilterTest {

    @Test
    @DisplayName("SSE timeout 후 ASYNC dispatch에서는 JWT 인증 필터를 다시 실행하지 않는다")
    void skipsAsyncDispatchAfterSseTimeout() {
        JwtAuthenticationFilter filter = new JwtAuthenticationFilter(
                mock(JwtUtil.class), mock(TokenRevocationService.class)
        );

        assertThat(filter.shouldNotFilterAsyncDispatch()).isTrue();
    }
}
