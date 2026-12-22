package com.ticketing.backend.domain.practice.service;

public class PracticeSubmissionConflictException extends RuntimeException {
    public PracticeSubmissionConflictException() {
        super("같은 제출 ID에 서로 다른 챌린지 기록이 있습니다.");
    }
}
