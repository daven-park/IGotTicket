package com.ticketing.backend.domain.queue.model;

import java.util.UUID;

public record QueueAdmission(
        UUID sessionUuid,
        Long userId,
        Long concertId,
        String token
) {
}
