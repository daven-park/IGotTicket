package com.ticketing.backend.domain.queue.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.UUID;

public record QueueTakeoverRequest(
        @NotNull UUID uuid,
        @NotBlank @Size(max = 100) String clientId
) {
}
