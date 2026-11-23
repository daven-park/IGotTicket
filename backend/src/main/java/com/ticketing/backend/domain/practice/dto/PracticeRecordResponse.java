package com.ticketing.backend.domain.practice.dto;

import com.ticketing.backend.domain.practice.entity.PracticeBest;

public record PracticeRecordResponse(int round, long totalMs) {
    public static PracticeRecordResponse from(PracticeBest best) {
        return new PracticeRecordResponse(best.getReachedRound(), best.getTotalMs());
    }
}
