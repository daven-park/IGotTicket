package com.ticketing.backend.global.observability;

import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Central registry for application metric names and labels.
 *
 * Keep unbounded values such as user IDs, session UUIDs, and tokens out of
 * metric labels. They belong in logs/traces, not in Prometheus time series.
 */
@Component
public class TicketingMetrics {
    private static final String BOOKING_ATTEMPT = "booking.attempt";
    private static final String BOOKING_SUCCESS = "booking.success";
    private static final String BOOKING_CONFLICT = "booking.conflict";
    private static final String BOOKING_ERROR = "booking.error";
    private static final String BOOKING_CANCEL = "booking.cancel";
    private static final String BOOKING_RESERVATION = "booking.reservation";

    private static final String QUEUE_ENTER = "queue.enter";
    private static final String QUEUE_REPLACE = "queue.replace";
    private static final String QUEUE_TAKEOVER = "queue.takeover";
    private static final String QUEUE_EXIT = "queue.exit";
    private static final String QUEUE_ADMIT = "queue.admit";
    private static final String QUEUE_TOKEN_ISSUED = "queue.token.issued";
    private static final String QUEUE_SESSION_EXPIRED = "queue.session.expired";
    private static final String QUEUE_ADMISSION = "queue.admission";

    private static final long INELIGIBLE_QUEUE_TARGET_TTL_NANOS = Duration.ofSeconds(5).toNanos();
    private static final int MAX_INELIGIBLE_QUEUE_TARGETS = 1024;

    private final MeterRegistry registry;
    private final ConcertRepository concertRepository;
    private final Map<Long, QueueSnapshot> queueSnapshots = new ConcurrentHashMap<>();
    private final LinkedHashMap<Long, Long> ineligibleQueueTargets = new LinkedHashMap<>();
    private final Timer queueWait;
    private final AtomicLong queueSchedulerEnabled = new AtomicLong();
    private final AtomicLong queueSchedulerLastSuccess = new AtomicLong();
    private final AtomicLong bookingSeatMismatch = new AtomicLong();
    private final AtomicLong bookingSeatConsistencyEnabled = new AtomicLong();
    private final AtomicLong bookingSeatConsistencyLastSuccess = new AtomicLong();

    public TicketingMetrics(MeterRegistry registry, ConcertRepository concertRepository) {
        this.registry = registry;
        this.concertRepository = concertRepository;
        queueWait = Timer.builder("queue.admission.wait")
                .description("Elapsed time from queue entry to successful admission")
                .publishPercentileHistogram()
                .minimumExpectedValue(Duration.ofMillis(10))
                .maximumExpectedValue(Duration.ofDays(1))
                .serviceLevelObjectives(Duration.ofMinutes(5))
                .register(registry);
        registry.gauge("queue.scheduler.enabled", queueSchedulerEnabled);
        registry.gauge("queue.scheduler.last.success.timestamp.seconds", queueSchedulerLastSuccess);
        registry.gauge("booking.seat.inconsistencies", bookingSeatMismatch);
        registry.gauge("booking.seat.consistency.enabled", bookingSeatConsistencyEnabled);
        registry.gauge("booking.seat.consistency.last.success.timestamp.seconds", bookingSeatConsistencyLastSuccess);
    }

    public void queueAdmissionWait(String enteredAt, Instant admittedAt) {
        try {
            Duration elapsed = Duration.between(Instant.parse(enteredAt), admittedAt);
            if (!elapsed.isNegative() && elapsed.toSeconds() <= 86400) {
                queueWait.record(elapsed);
            }
        } catch (DateTimeParseException ignored) {
            // An old or malformed timestamp does not affect the successful Redis admission.
        }
    }

    public void queueSchedulerEnabled(boolean enabled) {
        queueSchedulerEnabled.set(enabled ? 1 : 0);
    }

    public void queueSchedulerSucceeded(Instant now) {
        queueSchedulerLastSuccess.set(now.getEpochSecond());
    }

    public void bookingSeatConsistencySample(long mismatches, Instant now) {
        bookingSeatMismatch.set(mismatches);
        bookingSeatConsistencyLastSuccess.set(now.getEpochSecond());
    }

    public void bookingSeatConsistencyEnabled() {
        bookingSeatConsistencyEnabled.set(1);
    }

    public void bookingAttempt() {
        increment(BOOKING_ATTEMPT);
    }

    public void bookingSuccess() {
        increment(BOOKING_SUCCESS);
    }

    public void bookingConflict(String reason) {
        increment(BOOKING_CONFLICT, "reason", reason);
    }

    public void bookingError(String reason) {
        increment(BOOKING_ERROR, "reason", reason);
    }

    public void bookingCancel() {
        increment(BOOKING_CANCEL);
    }

    public void bookingReservation(String outcome) {
        increment(BOOKING_RESERVATION, "outcome", outcome);
    }

    public void queueEnter(String outcome) {
        increment(QUEUE_ENTER, "outcome", outcome);
    }

    public void queueEntryContention(String outcome) {
        increment("queue.entry.contention", "outcome", outcome);
    }

    public void queueReplace() {
        increment(QUEUE_REPLACE);
    }

    public void queueTakeover() {
        increment(QUEUE_TAKEOVER);
    }

    public void queueExit() {
        increment(QUEUE_EXIT);
    }

    public void queueAdmit() {
        increment(QUEUE_ADMIT);
    }

    public void queueTokenIssued() {
        increment(QUEUE_TOKEN_ISSUED);
    }

    public void queueSessionExpired(String status) {
        increment(QUEUE_SESSION_EXPIRED, "status", status);
    }

    public void queueAdmission(String outcome) {
        increment(QUEUE_ADMISSION, "outcome", outcome);
    }

    /**
     * Updates bounded, per-concert queue gauges. Concert ID is the only
     * dynamic label; user IDs, session UUIDs, and tokens are excluded.
     */
    public void updateQueueSnapshot(Long concertId, long activeSessions, long waitingUsers,
                                    long estimatedWaitSeconds) {
        QueueSnapshot snapshot = queueSnapshots.get(concertId);
        if (snapshot != null) {
            snapshot.update(activeSessions, waitingUsers, estimatedWaitSeconds);
            return;
        }

        synchronized (ineligibleQueueTargets) {
            Long checkedAt = ineligibleQueueTargets.get(concertId);
            if (checkedAt != null && System.nanoTime() - checkedAt < INELIGIBLE_QUEUE_TARGET_TTL_NANOS) {
                return;
            }
        }

        // An availability request can publish before the scheduler's first sample.
        var eligible = concertRepository.findQueueEligibleConcerts(concertId);
        if (eligible.isEmpty()) {
            synchronized (ineligibleQueueTargets) {
                ineligibleQueueTargets.putLast(concertId, System.nanoTime());
                if (ineligibleQueueTargets.size() > MAX_INELIGIBLE_QUEUE_TARGETS) {
                    ineligibleQueueTargets.pollFirstEntry();
                }
            }
            return;
        }

        updateQueueSnapshot(concertId, eligible.getFirst().getKind(), activeSessions, waitingUsers, estimatedWaitSeconds);
    }

    public void updateQueueSnapshot(Long concertId, ConcertKind kind, long activeSessions, long waitingUsers,
                                    long estimatedWaitSeconds) {
        QueueSnapshot snapshot = queueSnapshots.computeIfAbsent(concertId, id -> registerQueueGauges(id, kind));
        snapshot.update(activeSessions, waitingUsers, estimatedWaitSeconds);
    }

    public void removeInactiveRealQueueGauges(Set<Long> eligibleConcertIds) {
        queueSnapshots.forEach((concertId, snapshot) -> {
            if (snapshot.kind() == ConcertKind.REAL && !eligibleConcertIds.contains(concertId)) {
                queueSnapshots.computeIfPresent(concertId, (id, current) -> {
                    if (current != snapshot) {
                        return current;
                    }
                    current.gauges().forEach(gauge -> registry.remove(gauge.meter()));
                    return null;
                });
            }
        });
    }

    private QueueSnapshot registerQueueGauges(Long concertId, ConcertKind kind) {
        String tag = String.valueOf(concertId);
        return new QueueSnapshot(kind,
                registerQueueGauge("queue.active.sessions", "Current READY queue sessions", tag),
                registerQueueGauge("queue.waiting.users", "Current WAITING queue sessions", tag),
                registerQueueGauge("queue.estimated.wait.seconds", "Estimated queue wait time", tag));
    }

    private QueueGauge registerQueueGauge(String name, String description, String concertTag) {
        AtomicLong value = new AtomicLong();
        Gauge meter = Gauge.builder(name, value, AtomicLong::get)
                .description(description).tag("concert_id", concertTag).register(registry);
        return new QueueGauge(value, meter);
    }

    private void increment(String name, String... tags) {
        Counter.builder(name)
                .tags(tags)
                .register(registry)
                .increment();
    }

    private record QueueGauge(AtomicLong value, Gauge meter) {}

    private record QueueSnapshot(ConcertKind kind, QueueGauge activeSessions, QueueGauge waitingUsers,
                                 QueueGauge estimatedWaitSeconds) {
        void update(long active, long waiting, long estimatedWait) {
            activeSessions.value().set(active);
            waitingUsers.value().set(waiting);
            estimatedWaitSeconds.value().set(estimatedWait);
        }

        List<QueueGauge> gauges() {
            return List.of(activeSessions, waitingUsers, estimatedWaitSeconds);
        }
    }
}
