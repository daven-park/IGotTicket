package com.ticketing.backend.domain.user.service;

import com.ticketing.backend.domain.user.dto.UpdateMyProfileRequest;
import com.ticketing.backend.domain.user.dto.UserResponse;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class UserService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;

    public UserResponse getMe(Authentication authentication) {
        User user = findAuthenticatedUser(authentication);
        return UserResponse.from(user);
    }

    @Transactional
    public UserResponse updateMe(Authentication authentication, UpdateMyProfileRequest request) {
        User user = findAuthenticatedUser(authentication);
        user.changeName(request.name().trim());
        if (StringUtils.hasText(request.password())) {
            user.changePassword(passwordEncoder.encode(request.password()));
        }
        return UserResponse.from(user);
    }

    private User findAuthenticatedUser(Authentication authentication) {
        if (authentication == null) {
            throw new UnauthorizedException("인증 정보가 없습니다.");
        }

        Object principal = authentication.getPrincipal();
        if (!(principal instanceof AuthenticatedUser authenticatedUser)) {
            throw new UnauthorizedException("유효하지 않은 인증 정보입니다.");
        }

        return userRepository.findById(authenticatedUser.getId())
                .orElseThrow(() -> new EntityNotFoundException("사용자를 찾을 수 없습니다. id=" + authenticatedUser.getId()));
    }
}
