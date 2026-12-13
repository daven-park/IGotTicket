package com.ticketing.backend.global.observability;

import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueAvailabilityService;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Instant;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class TicketingMetricsTest {
    private PrometheusMeterRegistry registry;
    private TicketingMetrics metrics;

    @BeforeEach
    void setUp() {
        registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        var concerts = mock(ConcertRepository.class);
        when(concerts.findQueueEligibleConcerts(1L)).thenReturn(List.of(Concert.builder().build()));
        metrics = new TicketingMetrics(registry, concerts);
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
    @DisplayName("UIR-REAL-05 caches ineligible queue snapshot targets")
    void cachesIneligibleTargets() {
        var concerts = mock(ConcertRepository.class);
        var metrics = new TicketingMetrics(registry, concerts);

        metrics.updateQueueSnapshot(2L, 3, 12, 3);
        metrics.updateQueueSnapshot(2L, 4, 14, 4);

        verify(concerts).findQueueEligibleConcerts(2L);
        assertThat(registry.find("queue.active.sessions").tag("concert_id", "2").gauge()).isNull();
    }

    @Test
    @DisplayName("UIR-REAL-05 evicts the oldest ineligible queue target when the cache exceeds capacity")
    void updateQueueSnapshot_cacheExceedsCapacity_rechecksEvictedTarget() {
        var concerts = mock(ConcertRepository.class);
        var metrics = new TicketingMetrics(registry, concerts);
        when(concerts.findQueueEligibleConcerts(1L))
                .thenReturn(List.of())
                .thenReturn(List.of(Concert.builder().build()));

        for (long concertId = 1; concertId <= 1025; concertId++) {
            metrics.updateQueueSnapshot(concertId, 0, 0, 0);
        }

        var cachedTargets = (Map<?, ?>) ReflectionTestUtils.getField(metrics, "ineligibleQueueTargets");
        assertThat(cachedTargets).hasSize(1024);
        assertThat(cachedTargets.containsKey(1L)).isFalse();

        metrics.updateQueueSnapshot(1L, 3, 12, 3);

        verify(concerts, times(2)).findQueueEligibleConcerts(1L);
        assertThat(registry.get("queue.active.sessions").tag("concert_id", "1").gauge().value()).isEqualTo(3);
    }

    @Test
    @DisplayName("UIR-REAL-05 does not block another snapshot on a colliding concert id")
    void doesNotHoldSnapshotMapDuringLookup() throws Exception {
        var concerts = mock(ConcertRepository.class);
        var metrics = new TicketingMetrics(registry, concerts);
        var lookupStarted = new CountDownLatch(1);
        var releaseLookup = new CountDownLatch(1);
        when(concerts.findQueueEligibleConcerts(1L)).thenAnswer(invocation -> {
            lookupStarted.countDown();
            assertThat(releaseLookup.await(15, TimeUnit.SECONDS)).isTrue();
            return List.of();
        });

        long collidingId = 1L << 32;
        var lookup = CompletableFuture.runAsync(() -> metrics.updateQueueSnapshot(1L, 0, 0, 0));
        try {
            assertThat(lookupStarted.await(5, TimeUnit.SECONDS)).isTrue();
            CompletableFuture.runAsync(() ->
                    metrics.updateQueueSnapshot(collidingId, ConcertKind.NORMAL, 1, 0, 0))
                    .get(3, TimeUnit.SECONDS);
        } finally {
            releaseLookup.countDown();
            lookup.get(5, TimeUnit.SECONDS);
        }

        assertThat(registry.get("queue.active.sessions").tag("concert_id", Long.toString(collidingId))
                .gauge().value()).isEqualTo(1);
    }

    @Nested
    @DisplayName("UIR-REAL-05")
    class RealRoomGauges extends RealModeTestSupport {
        @Autowired
        private ConcertRepository concerts;
        @Autowired
        private StringRedisTemplate redis;
        @Autowired
        private QueueProperties properties;

        @Test
        @DisplayName("UIR-REAL-05 registers queue gauges only for normal concerts and active real rooms")
        void queueGauges_followRealRoomLifecycle() throws Exception {
            long normal = concerts.save(Concert.builder().title("Normal concert").artist("Artist").venue("Venue")
                    .concertDate(LocalDateTime.of(2026, 1, 1, 19, 0)).build()).getId();
            long active = createRoom(createUser("active@example.test")).get("concertId").asLong();
            long closed = createRoom(createUser("closed@example.test")).get("concertId").asLong();
            db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE concert_id = ?", closed);
            var metrics = new TicketingMetrics(registry, concerts);
            var scheduler = new QueueAdmissionScheduler(
                    properties, concerts, redis, mock(QueueSseEmitterRegistry.class), metrics);
            var availability = new QueueAvailabilityService(redis, properties, concerts, metrics);

            scheduler.processQueues();

            assertQueueGaugesPresent(normal);
            assertQueueGaugesPresent(active);
            assertThat(registry.scrape()).doesNotContain("concert_id=\"" + closed + "\"");

            db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE concert_id = ?", active);
            scheduler.processQueues();
            assertThat(registry.scrape()).doesNotContain("concert_id=\"" + active + "\"");

            availability.isQueueRequired(active);

            assertQueueGaugesPresent(normal);
            assertThat(registry.scrape()).doesNotContain("concert_id=\"" + active + "\"");
        }

        private void assertQueueGaugesPresent(long concertId) {
            String tag = "{concert_id=\"" + concertId + "\"}";
            assertThat(registry.scrape()).contains("queue_active_sessions" + tag,
                    "queue_waiting_users" + tag, "queue_estimated_wait_seconds" + tag);
        }
    }

    @Test
    void obs21MeasuresRealQueueWaitAndSkipsInvalidTimestamps() {
        Instant ready = Instant.parse("2026-11-29T00:00:15Z");
        metrics.queueAdmissionWait("2026-11-29T00:00:10Z", ready);
        metrics.queueAdmissionWait("", ready);
        metrics.queueAdmissionWait("invalid", ready);
        metrics.queueAdmissionWait("2026-11-29T00:00:16Z", ready);
        metrics.queueAdmissionWait("1900-01-01T00:00:00Z", ready);
        var timer = registry.get("queue.admission.wait").timer();
        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(TimeUnit.SECONDS)).isEqualTo(5);
        assertThat(timer.getId().getTags()).isEmpty();
        assertThat(registry.scrape()).contains("queue_admission_wait_seconds_bucket");
        assertThat(registry.scrape())
                .containsPattern("queue_admission_wait_seconds_bucket\\{le=\"86400(?:\\.0)?\"}");
    }

    @Test
    void obs21And22ReportSchedulerStateAndLastSuccessfulSamples() {
        Instant now = Instant.parse("2026-11-29T00:00:15Z");
        assertThat(registry.get("queue.scheduler.enabled").gauge().value()).isZero();
        metrics.queueSchedulerEnabled(true);
        metrics.queueSchedulerEnabled(false);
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

    @Test
    void obs22MaintainsLastGoodSnapshotWhenDatabaseQueryFails() {
        BookingRepository bookings = mock(BookingRepository.class);
        when(bookings.countInconsistentSeats()).thenReturn(2L).thenThrow(new IllegalStateException());
        SeatConsistencyMonitor monitor = new SeatConsistencyMonitor(bookings, metrics);
        assertThat(SeatConsistencyMonitor.seatConsistencyScheduler().getThreadNamePrefix())
                .isEqualTo("seat-consistency-");
        monitor.sample();
        double timestamp = registry.get("booking.seat.consistency.last.success.timestamp.seconds").gauge().value();
        assertThat(timestamp).isPositive();
        assertThatThrownBy(monitor::sample).isInstanceOf(IllegalStateException.class);
        assertThat(registry.get("booking.seat.consistency.enabled").gauge().value()).isEqualTo(1);
        assertThat(registry.get("booking.seat.inconsistencies").gauge().value()).isEqualTo(2);
        assertThat(registry.get("booking.seat.consistency.last.success.timestamp.seconds").gauge().value())
                .isEqualTo(timestamp);
    }
}
