package com.ticketing.backend.domain.real.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonUnwrapped;
import com.ticketing.backend.domain.real.entity.RealRoomMode;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;

public record RealRoomResponse(
        long roomId,
        Long concertId,
        RealRoomStatus status,
        String openAt,
        String expiresAt,
        Briefing briefing,
        @JsonInclude(JsonInclude.Include.NON_NULL) RealRoomMode mode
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
