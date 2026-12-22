package com.ticketing.backend.domain.practice.service;

import com.ticketing.backend.domain.practice.dto.PracticePointsStatus;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.entity.PracticeResult;

import java.util.Optional;

public interface PracticePointsHook {
    PracticeResultResponse recordChallenge(Long userId, PracticeResult result, PracticeResultRequest request,
                                           boolean bestUpdated);

    default Optional<PracticeResultResponse> existingChallenge(Long userId, PracticeResultRequest request) {
        return Optional.empty();
    }

    default Optional<PracticePointsStatus> challengePoints(Long userId, long resultId) {
        return Optional.empty();
    }
}
