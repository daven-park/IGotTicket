package com.ticketing.backend.domain.points;

import com.ticketing.backend.domain.real.PublicRoundTestSupport;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.mockito.Mockito.when;

public abstract class PointsTestSupport extends PublicRoundTestSupport {

    protected static final Instant MIDNIGHT = Instant.parse("2026-12-12T15:00:00Z");

    @MockitoBean(name = "pointsClock")
    Clock clock;

    @BeforeEach
    void setPointsTime() {
        time(MIDNIGHT.minusSeconds(1));
    }

    @BeforeEach
    @AfterEach
    void cleanPracticeRecords() {
        db.execute("TRUNCATE TABLE practice_result, practice_best RESTART IDENTITY");
    }

    protected void time(Instant instant) {
        when(clock.instant()).thenReturn(instant);
    }

    protected void insertGrant(long user, int amount, String source, String key, Instant at) {
        db.update("""
                INSERT INTO point_ledger (user_id, amount, source_type, source_key, created_at)
                VALUES (?, ?, ?, ?, ?)
                """, user, amount, source, key, utc(at));
    }

    protected List<Integer> amounts(long user) {
        return db.queryForList("SELECT amount FROM point_ledger WHERE user_id = ? ORDER BY id", Integer.class, user);
    }

    protected static OffsetDateTime utc(Instant at) {
        return at.atOffset(ZoneOffset.UTC);
    }

    protected void rejectGrants(String source) {
        if (Boolean.TRUE.equals(db.queryForObject("SELECT to_regclass('point_ledger') IS NOT NULL", Boolean.class))) {
            db.execute("ALTER TABLE point_ledger ADD CONSTRAINT test_reject_grants CHECK (source_type <> '"
                    + source + "') NOT VALID");
        }
    }

    protected void allowGrants() {
        db.execute("ALTER TABLE IF EXISTS point_ledger DROP CONSTRAINT IF EXISTS test_reject_grants");
    }

    protected static <T> List<T> concurrently(List<Callable<T>> actions) throws Exception {
        var ready = new CountDownLatch(actions.size());
        var start = new CountDownLatch(1);
        try (var executor = Executors.newFixedThreadPool(actions.size())) {
            var futures = actions.stream().map(action -> executor.submit(() -> {
                ready.countDown();
                if (!start.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Concurrent actions did not start");
                }
                return action.call();
            })).toList();
            try {
                if (!ready.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Concurrent workers were not ready");
                }
            } finally {
                start.countDown();
            }
            var results = new ArrayList<T>();
            for (var future : futures) {
                results.add(future.get(15, TimeUnit.SECONDS));
            }
            return results;
        }
    }
}
