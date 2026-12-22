package com.ticketing.backend.domain.practice.dto;

import com.fasterxml.jackson.annotation.JsonInclude;

import static com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL;

@JsonInclude(NON_NULL)
public record PracticePointsStatus(String pointsStatus, Integer pointsGranted) {
    public static PracticePointsStatus fromAmount(Integer amount) {
        return new PracticePointsStatus(amount == null ? "PENDING" : "SETTLED", amount);
    }
}
