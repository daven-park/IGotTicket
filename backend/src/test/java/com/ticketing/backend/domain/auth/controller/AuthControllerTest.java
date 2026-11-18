package com.ticketing.backend.domain.auth.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.auth.service.AuthService;
import com.ticketing.backend.domain.auth.service.LoginConcurrencyLimiter;
import com.ticketing.backend.global.exception.GlobalExceptionHandler;
import com.ticketing.backend.global.exception.LoginOverloadedException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.DisplayName;
import com.ticketing.backend.domain.auth.dto.LogoutRequest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.util.Map;
import java.util.UUID;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class AuthControllerTest {
    @Test
    @DisplayName("R1-AUTH-06 null logout authorization is rejected before service invocation")
    void directLogoutRejectsMissingAuthorization() {
        AuthService auth = mock(AuthService.class);
        AuthController controller = new AuthController(auth, mock(LoginConcurrencyLimiter.class));
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> controller.logout(null, new LogoutRequest(UUID.randomUUID().toString())))
                .isInstanceOf(IllegalArgumentException.class);
        verifyNoInteractions(auth);
    }

    @Test
    void loginOverloadReturns429AndRetryAfterWithoutCallingAuthService() throws Exception {
        AuthService auth = mock(AuthService.class);
        LoginConcurrencyLimiter limiter = mock(LoginConcurrencyLimiter.class);
        when(limiter.execute(any())).thenThrow(new LoginOverloadedException(3));
        var mvc = MockMvcBuilders.standaloneSetup(new AuthController(auth, limiter))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content(new ObjectMapper().writeValueAsString(Map.of(
                                "email", "member@example.test", "password", UUID.randomUUID().toString()))))
                .andExpect(status().isTooManyRequests()).andExpect(header().string("Retry-After", "3"))
                .andExpect(jsonPath("$.success").value(false));
        verifyNoInteractions(auth);
    }

    @Test
    void logoutRejectsNonBearerAuthorizationBeforeCallingService() throws Exception {
        AuthService auth = mock(AuthService.class);
        var mvc = MockMvcBuilders.standaloneSetup(new AuthController(auth, mock(LoginConcurrencyLimiter.class)))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
        mvc.perform(post("/api/auth/logout").header("Authorization", "Basic " + UUID.randomUUID())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(new ObjectMapper().writeValueAsString(Map.of("refreshToken", UUID.randomUUID().toString()))))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        verifyNoInteractions(auth);
    }
}
