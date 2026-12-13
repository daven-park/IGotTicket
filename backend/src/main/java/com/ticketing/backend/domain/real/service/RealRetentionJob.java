package com.ticketing.backend.domain.real.service;

import net.javacrumbs.shedlock.core.LockConfiguration;
import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Map;

@Component
public class RealRetentionJob implements Runnable {

    private final LockingTaskExecutor locks;
    private final TransactionTemplate transactions;
    private final NamedParameterJdbcTemplate db;
    private final RealRetentionQueueCleanup queues;
    private final Clock clock;
    private final Duration retention;
    private final int batch;

    public RealRetentionJob(LockingTaskExecutor locks, PlatformTransactionManager transactionManager,
                            NamedParameterJdbcTemplate db, RealRetentionQueueCleanup queues,
                            @Qualifier("realClock") Clock clock,
                            @Value("${real.retention.days}") int days, @Value("${real.retention.batch}") int batch) {
        if (days < 1 || batch < 1) {
            throw new IllegalArgumentException("Real retention days and batch must be positive");
        }
        this.locks = locks;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.db = db;
        this.queues = queues;
        this.clock = clock;
        this.retention = Duration.ofDays(days);
        this.batch = batch;
    }

    @Bean(defaultCandidate = false)
    static ThreadPoolTaskScheduler realRetentionScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setThreadNamePrefix("real-retention-");
        return scheduler;
    }

    @Override
    @Scheduled(scheduler = "realRetentionScheduler", cron = "${real.retention.cron}", zone = "UTC")
    public void run() {
        Instant now = clock.instant();
        var lock = new LockConfiguration(now, "real-retention", Duration.ofHours(2), Duration.ofHours(1));
        var cutoff = now.minus(retention).atOffset(ZoneOffset.UTC);
        locks.executeWithLock((Runnable) () -> {
            Boolean processedBatch;
            do {
                processedBatch = transactions.execute(status -> cleanBatch(cutoff));
            } while (Boolean.TRUE.equals(processedBatch));
        }, lock);
    }

    private boolean cleanBatch(OffsetDateTime cutoff) {
        var concertIds = db.queryForList("""
                SELECT room.concert_id
                FROM real_rooms room JOIN concerts concert ON concert.id = room.concert_id
                WHERE room.status = 'CLOSED' AND room.closed_at < :cutoff AND concert.kind = 'REAL'
                ORDER BY room.closed_at, room.id
                LIMIT :batch FOR UPDATE OF room
                """, Map.of("cutoff", cutoff, "batch", batch), Long.class);
        if (concertIds.isEmpty()) {
            return false;
        }
        var params = Map.of("concertIds", concertIds);
        db.update("""
                UPDATE real_room_entries entry
                SET booked_seat_grade = seat.grade, booked_seat_section = seat.section,
                    booked_seat_row = seat.seat_row, booked_seat_number = seat.seat_number, booked_seat_id = NULL
                FROM real_rooms room, seats seat
                WHERE room.concert_id IN (:concertIds) AND entry.room_id = room.id AND seat.id = entry.booked_seat_id
                """, params);
        db.update("""
                UPDATE real_rooms room
                SET concert_id = NULL, archived_sold_out = concert.available_seats = 0
                FROM concerts concert WHERE concert.id = room.concert_id AND concert.id IN (:concertIds)
                """, params);
        db.update("DELETE FROM bookings WHERE concert_id IN (:concertIds)", params);
        db.update("DELETE FROM seats WHERE concert_id IN (:concertIds)", params);
        db.update("DELETE FROM concerts WHERE id IN (:concertIds)", params);

        // Keep the database work retryable if Redis fails before the transaction commits.
        concertIds.forEach(queues::deleteConcertKeys);
        return true;
    }
}
