package com.ticketing.backend.domain.real.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.real.entity.RealRoomMode;

public record RealResultResponse(
        Outcome outcome,
        Long clickMs,
        Integer queuePosition,
        Integer queueTotal,
        int realCount,
        int botCount,
        ResultSeat seat,
        Long totalMs,
        @JsonInclude(JsonInclude.Include.NON_NULL) RealRoomMode mode,
        int pointsGranted
) {
    public enum Outcome {
        SUCCESS, SOLD_OUT, NOT_FINISHED
    }

    public record ResultSeat(SeatGrade grade, String section, String row, int number) {}
}
