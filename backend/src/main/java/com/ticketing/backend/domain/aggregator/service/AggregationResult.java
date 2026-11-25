package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;

public record AggregationResult(
        ConcertSource source,
        AggregationOutcome outcome,
        int collected,
        int inserted,
        int updated
) {
    /** A run that ended before touching the DB (skipped or failed). */
    public static AggregationResult notSynced(ConcertSource source, AggregationOutcome outcome) {
        return new AggregationResult(source, outcome, 0, 0, 0);
    }
}
