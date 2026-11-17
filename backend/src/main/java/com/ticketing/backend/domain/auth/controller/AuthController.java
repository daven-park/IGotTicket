package com.ticketing.backend.domain.auth.controller;

import com.ticketing.backend.domain.auth.dto.AccessTokenResponse;
import com.ticketing.backend.domain.auth.dto.LoginRequest;
import com.ticketing.backend.domain.auth.dto.LoginResponse;
import com.ticketing.backend.domain.auth.dto.LogoutRequest;
import com.ticketing.backend.domain.auth.dto.RefreshTokenRequest;
import com.ticketing.backend.domain.auth.dto.SignupRequest;
import com.ticketing.backend.domain.auth.service.AuthService;
import com.ticketing.backend.domain.auth.service.LoginConcurrencyLimiter;
import com.ticketing.backend.domain.user.dto.UserResponse;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;
    private final LoginConcurrencyLimiter loginConcurrencyLimiter;

    @PostMapping("/signup")
    public ResponseEntity<ApiResponse<UserResponse>> signup(@RequestBody @Valid SignupRequest request) {
        UserResponse response = authService.signup(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success(response));
    }

    @PostMapping("/login")
    public ResponseEntity<ApiResponse<LoginResponse>> login(@RequestBody @Valid LoginRequest request) {
        LoginResponse response = loginConcurrencyLimiter.execute(() -> authService.login(request));
        return ResponseEntity.ok(ApiResponse.success(response));
    }

    @PostMapping("/refresh")
    public ResponseEntity<ApiResponse<AccessTokenResponse>> refresh(@RequestBody @Valid RefreshTokenRequest request) {
        return ResponseEntity.ok(ApiResponse.success(authService.refresh(request)));
    }

    @PostMapping("/logout")
    public ResponseEntity<ApiResponse<Void>> logout(
            @RequestHeader(HttpHeaders.AUTHORIZATION) String authorization,
            @RequestBody @Valid LogoutRequest request
    ) {
        authService.logout(extractBearerToken(authorization), request.refreshToken());
        return ResponseEntity.ok(ApiResponse.successMessage("로그아웃 되었습니다."));
    }
    private String extractBearerToken(String authorization) {
        String prefix = "Bearer ";
        if (authorization == null || !authorization.startsWith(prefix)) {
            throw new IllegalArgumentException("Bearer access token이 필요합니다.");
        }
        return authorization.substring(prefix.length());
    }
}
