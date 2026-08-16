package com.ticketing.backend.domain.queue.dto;


import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record QueueEnterRequest(
        @NotNull @Positive Long concertId,
        @NotBlank @Size(max = 100) String clientId
) {
    public QueueEnterRequest(Long concertId) {
        this(concertId, "test-client");
    }
}
