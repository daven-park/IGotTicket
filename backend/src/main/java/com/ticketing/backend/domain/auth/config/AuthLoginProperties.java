package com.ticketing.backend.domain.auth.config;

import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "auth.login")
@Validated
public record AuthLoginProperties(
        @Positive int maxConcurrent,
        @Positive long retryAfterSeconds
) {
}
