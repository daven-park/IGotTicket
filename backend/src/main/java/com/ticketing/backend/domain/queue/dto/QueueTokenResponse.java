package com.ticketing.backend.domain.queue.dto;

import java.time.Instant;

public record QueueTokenResponse(
        String token,
        Long concertId,
        Instant expiresAt
) {
}
