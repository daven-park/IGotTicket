package com.ticketing.backend.domain.practice.service;

public class PracticeSubmissionLimitException extends RuntimeException {
    public static final int RETRY_AFTER_SECONDS = 60;

    public PracticeSubmissionLimitException() {
        super("기록 제출이 너무 잦습니다. 잠시 후 다시 시도해 주세요.");
    }
}
