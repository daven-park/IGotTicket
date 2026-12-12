package com.ticketing.backend.domain.real.dto;

import com.ticketing.backend.domain.concert.entity.SeatGrade;

public record RealResultResponse(
        Outcome outcome,
        Long clickMs,
        Integer queuePosition,
        Integer queueTotal,
        int realCount,
        int botCount,
        ResultSeat seat,
        Long totalMs
) {
    public enum Outcome {
        SUCCESS, SOLD_OUT, NOT_FINISHED
    }

    public record ResultSeat(SeatGrade grade, String section, String row, int number) {}
}
