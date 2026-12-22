package com.ticketing.backend.domain.practice.dto;

import com.fasterxml.jackson.annotation.JsonInclude;

import static com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL;

@JsonInclude(NON_NULL)
public record PracticeResultResponse(Long id, boolean bestUpdated, Integer pointsGranted, String pointsStatus) {
    public PracticeResultResponse(Long id, boolean bestUpdated, int pointsGranted) {
        this(id, bestUpdated, pointsGranted, null);
    }
}
