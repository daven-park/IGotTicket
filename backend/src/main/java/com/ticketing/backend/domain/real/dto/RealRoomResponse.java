package com.ticketing.backend.domain.real.dto;

import com.fasterxml.jackson.annotation.JsonUnwrapped;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;

public record RealRoomResponse(
        long roomId,
        long concertId,
        RealRoomStatus status,
        String openAt,
        String expiresAt,
        Briefing briefing
) {
    public record Briefing(
            @JsonUnwrapped RealTemplate template,
            int targetRound,
            String targetZone,
            String fallbackZone,
            int seats,
            int competitors
    ) {}
}
