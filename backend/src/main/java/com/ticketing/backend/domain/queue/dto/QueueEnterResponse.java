package com.ticketing.backend.domain.queue.dto;

import java.util.UUID;

public record QueueEnterResponse(
    UUID uuid,
    long position,
    long totalWaiting,
    long estimatedWaitSeconds
) {
}
