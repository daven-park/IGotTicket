package com.ticketing.backend.domain.real.dto;

import com.ticketing.backend.domain.real.entity.RealRoomStatus;

public record RealPublicRound(long roundId, RealRoomStatus status, String openAt,
                              RealRoomResponse.Briefing briefing, int joinedCount, boolean joined) {
}
