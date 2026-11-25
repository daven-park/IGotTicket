package com.ticketing.backend.domain.aggregator.service;

public enum AggregationOutcome {
    SUCCESS(false),
    FAILED(true),
    FAILED_EMPTY(true),
    SKIPPED_DISABLED(false),
    SKIPPED_NO_COLLECTOR(false);

    private final boolean failure;

    AggregationOutcome(boolean failure) {
        this.failure = failure;
    }

    public boolean isFailure() {
        return failure;
    }
}
