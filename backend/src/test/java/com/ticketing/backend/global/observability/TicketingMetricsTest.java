package com.ticketing.backend.global.observability;

import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class TicketingMetricsTest {
    private PrometheusMeterRegistry registry;
    private TicketingMetrics metrics;

    @BeforeEach
    void setUp() {
        registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        metrics = new TicketingMetrics(registry);
    }

    @Test
    void recordsBookingCountersWithBoundedReasonLabels() {
        metrics.bookingAttempt();
        metrics.bookingSuccess();
        metrics.bookingConflict("reservation_unavailable");

        assertThat(registry.get("booking.attempt").counter().count()).isEqualTo(1);
        assertThat(registry.get("booking.success").counter().count()).isEqualTo(1);
        assertThat(registry.get("booking.conflict")
                .tag("reason", "reservation_unavailable")
                .counter().count()).isEqualTo(1);
        assertThat(registry.scrape())
                .contains("booking_attempt_total 1.0")
                .contains("booking_success_total 1.0")
                .contains("booking_conflict_total{reason=\"reservation_unavailable\"} 1.0");
    }

    @Test
    void updatesPerConcertQueueGauges() {
        metrics.updateQueueSnapshot(1L, 3, 12, 3);

        assertThat(registry.get("queue.active.sessions")
                .tag("concert_id", "1").gauge().value()).isEqualTo(3);
        assertThat(registry.get("queue.waiting.users")
                .tag("concert_id", "1").gauge().value()).isEqualTo(12);
        assertThat(registry.get("queue.estimated.wait.seconds")
                .tag("concert_id", "1").gauge().value()).isEqualTo(3);
    }
}
