package com.ticketing.backend.domain.user.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateMyProfileRequest(
        @NotBlank @Size(max = 50) String name,
        @Size(min = 8, max = 100) String password
) {
}

