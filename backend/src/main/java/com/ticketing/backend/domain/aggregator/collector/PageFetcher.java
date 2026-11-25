package com.ticketing.backend.domain.aggregator.collector;

/** Fetches one page body. Implementations throw {@link SourceCollectionException} on failure. */
public interface PageFetcher {

    String fetch(String url);
}
