package com.ticketing.backend.domain.queue.dto;

import jakarta.validation.constraints.NotNull;

import java.util.UUID;

public record QueueExitRequest(
        @NotNull UUID uuid
        ) {
}
