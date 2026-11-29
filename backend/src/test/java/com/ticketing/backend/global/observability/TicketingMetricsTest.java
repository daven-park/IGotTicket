package com.ticketing.backend.global.observability;

import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.concurrent.TimeUnit;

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
    void exportsFixedQueueContentionOutcomesWithoutIdentityLabels() {
        metrics.queueEntryContention("snapshot_unavailable");
        metrics.queueEntryContention("retry_exhausted");
        assertThat(registry.scrape())
                .contains("queue_entry_contention_total{outcome=\"snapshot_unavailable\"} 1.0")
                .contains("queue_entry_contention_total{outcome=\"retry_exhausted\"} 1.0");
        assertThat(registry.get("queue.entry.contention").tag("outcome", "retry_exhausted")
                .counter().getId().getTags()).hasSize(1);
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

    @Test
    void obs21MeasuresRealQueueWaitAndSkipsInvalidTimestamps() {
        Instant ready = Instant.parse("2026-11-29T00:00:15Z");
        metrics.queueAdmissionWait("2026-11-29T00:00:10Z", ready);
        metrics.queueAdmissionWait("", ready);
        metrics.queueAdmissionWait("invalid", ready);
        metrics.queueAdmissionWait("2026-11-29T00:00:16Z", ready);
        var timer = registry.get("queue.admission.wait").timer();
        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(TimeUnit.SECONDS)).isEqualTo(5);
        assertThat(timer.getId().getTags()).isEmpty();
        assertThat(registry.scrape()).contains("queue_admission_wait_seconds_bucket");
    }

    @Test
    void obs21And22ReportSchedulerStateAndLastSuccessfulSamples() {
        Instant now = Instant.parse("2026-11-29T00:00:15Z");
        assertThat(registry.get("queue.scheduler.enabled").gauge().value()).isZero();
        metrics.queueSchedulerEnabled(true);
        metrics.queueSchedulerSucceeded(now);
        metrics.bookingSeatConsistencySample(3, now);
        assertThat(registry.scrape())
                .contains("queue_scheduler_enabled 1.0")
                .contains("booking_seat_inconsistencies 3.0");
        assertThat(registry.get("queue.scheduler.last.success.timestamp.seconds").gauge().value())
                .isEqualTo(now.getEpochSecond());
        assertThat(registry.get("booking.seat.consistency.last.success.timestamp.seconds").gauge().value())
                .isEqualTo(now.getEpochSecond());
    }
}
