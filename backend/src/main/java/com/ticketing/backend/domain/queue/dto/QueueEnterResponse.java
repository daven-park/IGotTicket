package com.ticketing.backend.domain.queue.dto;

import com.ticketing.backend.domain.queue.model.QueueSessionStatus;

import java.util.UUID;

public record QueueEnterResponse(
    UUID uuid,
    Long position,
    Long totalWaiting,
    Long estimatedWaitSeconds,
    QueueSessionStatus status,
    boolean reused,
    boolean owner,
    String ownerClientId
) {
}
