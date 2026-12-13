package com.ticketing.backend.domain.real.dto;

import com.ticketing.backend.domain.real.entity.RealBet;

import java.math.BigDecimal;

public record RealBetResponse(long id, long roomId, RealBet.Target target, int stake, BigDecimal multiplier,
                              RealBet.Status status, String createdAt, String settledAt) {

    public static RealBetResponse from(RealBet bet) {
        return new RealBetResponse(bet.getId(), bet.getRoomId(), bet.getTarget(), bet.getStake(), bet.getMultiplier(),
                bet.getStatus(), bet.getCreatedAt().toString(),
                bet.getSettledAt() == null ? null : bet.getSettledAt().toString());
    }
}
