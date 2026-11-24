package com.ticketing.backend.domain.aggregator.collector;

/**
 * A source could not be collected (site down, timeout, unexpected structure).
 * Messages never include response bodies.
 */
public class SourceCollectionException extends RuntimeException {

    public SourceCollectionException(String message) {
        super(message);
    }

    public SourceCollectionException(String message, Throwable cause) {
        super(message, cause);
    }
}
