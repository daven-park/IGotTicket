package com.ticketing.backend.domain.auth.service;

import com.ticketing.backend.domain.auth.dto.AccessTokenResponse;
import com.ticketing.backend.domain.auth.dto.AuthUserResponse;
import com.ticketing.backend.domain.auth.dto.LoginRequest;
import com.ticketing.backend.domain.auth.dto.LoginResponse;
import com.ticketing.backend.domain.auth.dto.RefreshTokenRequest;
import com.ticketing.backend.domain.auth.dto.SignupRequest;
import com.ticketing.backend.domain.user.dto.UserResponse;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.DuplicateEmailException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.util.JwtUtil;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtUtil jwtUtil;

    @Transactional
    public UserResponse signup(SignupRequest request) {
        String email = normalizeEmail(request.email());
        if (userRepository.existsByEmail(email)) {
            throw new DuplicateEmailException("이미 가입된 이메일입니다.");
        }

        User user = User.builder()
                .email(email)
                .password(passwordEncoder.encode(request.password()))
                .name(request.name().trim())
                .role(UserRole.USER)
                .build();

        User savedUser = userRepository.save(user);
        return UserResponse.from(savedUser);
    }

    public LoginResponse login(LoginRequest request) {
        // Keep BCrypt verification outside a service transaction so a DB connection is not held
        // while performing CPU-bound password verification and JWT creation.
        String email = normalizeEmail(request.email());
        User user = userRepository.findByEmail(email)
                .orElseThrow(() -> new UnauthorizedException("이메일 또는 비밀번호가 올바르지 않습니다."));

        if (!passwordEncoder.matches(request.password(), user.getPassword())) {
            throw new UnauthorizedException("이메일 또는 비밀번호가 올바르지 않습니다.");
        }

        String accessToken = jwtUtil.createAccessToken(user.getId(), user.getEmail(), user.getRole().name());
        String refreshToken = jwtUtil.createRefreshToken(user.getId());

        return new LoginResponse(accessToken, refreshToken, AuthUserResponse.from(user));
    }

    public AccessTokenResponse refresh(RefreshTokenRequest request) {
        String refreshToken = request.refreshToken();
        if (!jwtUtil.isValidToken(refreshToken) || !jwtUtil.isRefreshToken(refreshToken)) {
            throw new UnauthorizedException("유효하지 않은 refresh token 입니다.");
        }

        Long userId = jwtUtil.getUserId(refreshToken);
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new EntityNotFoundException("사용자를 찾을 수 없습니다. id=" + userId));

        String accessToken = jwtUtil.createAccessToken(user.getId(), user.getEmail(), user.getRole().name());
        return new AccessTokenResponse(accessToken);
    }

    public void logout() {
        // Phase 1: 서버 측 블랙리스트 없이 클라이언트 토큰 제거 방식
    }

    private String normalizeEmail(String email) {
        return email.trim().toLowerCase();
    }
}
