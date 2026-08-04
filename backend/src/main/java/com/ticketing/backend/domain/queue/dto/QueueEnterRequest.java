package com.ticketing.backend.domain.queue.dto;


import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

public record QueueEnterRequest(
        @NotNull @Positive Long concertId
) {
}
