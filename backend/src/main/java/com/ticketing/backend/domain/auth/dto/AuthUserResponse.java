package com.ticketing.backend.domain.auth.dto;

import com.ticketing.backend.domain.user.entity.User;

public record AuthUserResponse(
        Long id,
        String email,
        String name,
        String role
) {
    public static AuthUserResponse from(User user) {
        return new AuthUserResponse(
                user.getId(),
                user.getEmail(),
                user.getName(),
                user.getRole().name()
        );
    }
}

