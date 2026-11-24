package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;

import java.util.List;

/** Collects the public concert list of one ticket site. */
public interface ConcertSourceCollector {

    ConcertSource source();

    List<ScrapedConcert> collect(int maxPages);
}
