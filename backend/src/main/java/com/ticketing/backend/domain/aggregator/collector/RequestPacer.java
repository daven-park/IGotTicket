package com.ticketing.backend.domain.aggregator.collector;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

/** Keeps at least {@code interval} between consecutive requests to one site (AGG-07). */
public class RequestPacer {

    @FunctionalInterface
    interface Sleeper {
        void sleep(Duration duration) throws InterruptedException;
    }

    private final Duration interval;
    private final Clock clock;
    private final Sleeper sleeper;
    private Instant lastRequestAt;

    public RequestPacer(Duration interval, Clock clock) {
        this(interval, clock, Thread::sleep);
    }

    RequestPacer(Duration interval, Clock clock, Sleeper sleeper) {
        this.interval = interval;
        this.clock = clock;
        this.sleeper = sleeper;
    }

    public synchronized void awaitTurn() {
        if (lastRequestAt != null) {
            Duration remaining = Duration.between(clock.instant(), lastRequestAt.plus(interval));
            if (remaining.isPositive()) {
                sleep(remaining);
            }
        }
        lastRequestAt = clock.instant();
    }

    private void sleep(Duration duration) {
        try {
            sleeper.sleep(duration);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new SourceCollectionException("interrupted while waiting for request interval", e);
        }
    }
}
