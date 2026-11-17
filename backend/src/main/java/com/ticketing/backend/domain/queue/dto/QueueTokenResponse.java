package com.ticketing.backend.domain.queue.dto;

import java.time.LocalDateTime;

public record QueueTokenResponse(
        String token,
        Long concertId,
        LocalDateTime expiresAt
) {
}
