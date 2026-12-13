package com.ticketing.backend.domain.practice.service;

public interface PracticePointsHook {
    int grantChallenge(long userId, long resultId, int reachedRound, String submissionId);
}
