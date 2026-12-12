package com.ticketing.backend.domain.real.bot;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@DisplayName("UIR-REAL-04")
class RealBotSchedulerTest {

    @Test
    @DisplayName("UIR-REAL-04 scheduler runs the simulator at its returned deadline")
    void scheduler_dispatchesNextTickAtReturnedDeadline() throws InterruptedException {
        var simulator = mock(RealBotSimulator.class);
        var scheduler = new RealBotScheduler(simulator, Clock.systemUTC());
        var deadline = new AtomicReference<Instant>();
        var resumedAt = new AtomicReference<Instant>();
        var resumed = new CountDownLatch(1);
        when(simulator.tick(any())).thenAnswer(call -> {
            Instant now = call.getArgument(0);
            if (deadline.compareAndSet(null, now.plusMillis(20))) {
                return deadline.get();
            }
            resumedAt.set(now);
            resumed.countDown();
            return now.plusSeconds(60);
        });

        scheduler.start();
        try {
            assertThat(scheduler.isRunning()).isTrue();
            assertThat(resumed.await(5, TimeUnit.SECONDS)).isTrue();
            assertThat(resumedAt.get()).isAfterOrEqualTo(deadline.get());
        } finally {
            scheduler.stop();
        }
        assertThat(scheduler.isRunning()).isFalse();
    }
}
