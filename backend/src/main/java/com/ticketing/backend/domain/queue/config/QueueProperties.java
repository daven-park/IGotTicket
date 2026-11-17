package com.ticketing.backend.domain.queue.config;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "queue")
@Validated
public record QueueProperties(
        @Positive int maxConcurrent,
        @Positive int admitRatePerSecond,
        @Positive long tokenTtlSeconds,
        @Positive long schedulerDelayMs,
        @Positive long sseTimeoutMs,
        @Min(1) long waitingTtlSeconds,
        @Min(1) long readyTtlSeconds,
        @Min(1) long expiredSessionRetentionSeconds
) {
}
