package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.domain.real.bot.PublicRoundOpened;
import com.ticketing.backend.domain.real.config.RealPublicProperties;
import net.javacrumbs.shedlock.core.DefaultLockingTaskExecutor;
import net.javacrumbs.shedlock.core.LockProvider;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.convention.TestBean;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

@RecordApplicationEvents
class RealRoundSchedulerTest extends RealModeTestSupport {

    private static final Instant SLOT = Instant.parse("2027-01-01T00:00:00Z");

    @Autowired ApplicationContext context;
    @Autowired LockProvider lockProvider;
    @Autowired StringRedisTemplate redis;
    @Autowired ApplicationEvents events;
    @TestBean(methodName = "fixedClock", enforceOverride = true) Clock realClock;

    static Clock fixedClock() {
        return Clock.fixed(SLOT, ZoneOffset.UTC);
    }

    @Nested
    @DisplayName("UIR-ROUND-01")
    class Disabled {
        @Test
        @DisplayName("UIR-ROUND-01 expires existing rounds without opening or creating rounds when public mode is disabled")
        void expiresExistingRounds() {
            var lifecycle = context.getBean(RealRoundLifecycle.class);
            lifecycle.refresh(SLOT, SLOT);
            lifecycle.refresh(SLOT.plusSeconds(1800), SLOT.plusSeconds(1800));
            long user = createUser("disabled-round@example.test");
            db.update("INSERT INTO real_room_entries (room_id, user_id) VALUES (?, ?)", firstRound(), user);
            assertThat(statuses()).containsExactly("OPEN", "WAITING");
            long openedEvents = events.stream(PublicRoundOpened.class).count();

            tick(SLOT.plusSeconds(3600));
            assertThat(statuses()).containsExactly("CLOSED", "WAITING");
            assertThat(db.queryForObject("SELECT amount FROM point_ledger WHERE user_id = ?", Integer.class, user))
                    .isEqualTo(10);
            tick(SLOT.plusSeconds(5400));
            assertThat(statuses()).containsExactly("CLOSED", "CLOSED");
            assertThat(events.stream(PublicRoundOpened.class).count()).isEqualTo(openedEvents);
        }

        private List<String> statuses() {
            return db.queryForList("SELECT status FROM real_rooms ORDER BY slot_start", String.class);
        }
    }

    @Nested
    @DisplayName("UIR-ROUND-01")
    @TestPropertySource(properties = "real.public.enabled=true")
    class Creation {
        @Test
        @DisplayName("UIR-ROUND-01 uses the fixed slot clock in the test context")
        void usesFixedClock() {
            assertThat(context.getBean("realClock", Clock.class).instant()).isEqualTo(SLOT);
        }

        @Test
        @DisplayName("UIR-ROUND-01 creates one 500-seat round per slot and rotates the three templates")
        void rotatesTemplates() {
            for (int index = 0; index < 4; index++) {
                tick(SLOT.plusSeconds(index * 1800L));
            }
            assertThat(db.queryForList("SELECT template_id FROM real_rooms ORDER BY slot_start", String.class))
                    .containsExactly("last-train", "new-year-orchestra", "wave-band", "last-train");
            assertThat(db.queryForList("SELECT count(*) FROM seats GROUP BY concert_id", Integer.class))
                    .containsOnly(500).hasSize(4);
        }

        @Test
        @DisplayName("starts and stops the enabled public scheduler")
        void startsAndStops() {
            var rounds = mock(RealRoundLifecycle.class);
            var scheduler = new RealRoundScheduler(new DefaultLockingTaskExecutor(lockProvider), rounds,
                    realClock, context.getBean(RealPublicProperties.class), true);
            try {
                scheduler.start();
                scheduler.start();
                verify(rounds, timeout(5000)).refresh(SLOT, SLOT);
                assertThat(scheduler.isRunning()).isTrue();
            } finally {
                scheduler.stop();
            }
            scheduler.stop();
            assertThat(scheduler.isRunning()).isFalse();
            assertThat(context.getBean(RealRoundScheduler.class).isAutoStartup()).isFalse();
            context.getBean(RealRoundScheduler.class).start();
            assertThat(context.getBean(RealRoundScheduler.class).isRunning()).isFalse();
        }

        @Test
        @DisplayName("rejects non-positive public round timing settings")
        void positiveSettings() {
            assertThatIllegalArgumentException().isThrownBy(() -> new RealPublicProperties(true, 0, 30));
            assertThatIllegalArgumentException().isThrownBy(() -> new RealPublicProperties(true, 30, -1));
        }

        @Test
        @DisplayName("UIR-ROUND-01 creates a slot only once across instances and retries")
        void serializesAndDeduplicates() {
            var second = new RealRoundScheduler(new DefaultLockingTaskExecutor(lockProvider),
                    context.getBean(RealRoundLifecycle.class), realClock,
                    context.getBean(RealPublicProperties.class), false);
            var first = context.getBean(RealRoundScheduler.class);
            // Release once before the race only: releasing between the two calls would bypass the serialization.
            releaseRoundLock();
            CompletableFuture.allOf(CompletableFuture.runAsync(() -> first.tick(SLOT)),
                    CompletableFuture.runAsync(() -> second.tick(SLOT))).join();
            db.update("UPDATE real_rooms SET status = 'CLOSED'");
            tick(SLOT.plusSeconds(20));
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms", Integer.class)).isEqualTo(1);
        }
    }

    @Nested
    @DisplayName("UIR-ROUND-01")
    @TestPropertySource(properties = {"real.public.enabled=true", "real.public.interval-minutes=10", "real.public.lead-minutes=20"})
    class CustomSchedule {
        @Test
        @DisplayName("UIR-ROUND-01 opens rounds at the configured lead and keeps at most two non-closed rounds")
        void enforcesLeadAndCapacity() {
            tick(SLOT);
            tick(SLOT.plusSeconds(600));
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms WHERE status = 'WAITING'", Integer.class))
                    .isEqualTo(2);
            tick(SLOT.plusSeconds(1200));
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms", Integer.class)).isEqualTo(2);
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms WHERE status = 'OPEN'", Integer.class))
                    .isEqualTo(1);
            db.update("""
                    UPDATE concerts SET available_seats = 0 WHERE id = (
                        SELECT concert_id FROM real_rooms WHERE status = 'OPEN'
                    )
                    """);
            tick(SLOT.plusSeconds(1201));
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms", Integer.class)).isEqualTo(2);
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms WHERE status = 'CLOSED'", Integer.class))
                    .isEqualTo(1);
            tick(SLOT.plusSeconds(3000));
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms WHERE status <> 'CLOSED'", Integer.class))
                    .isEqualTo(2);
        }
    }

    @Nested
    @DisplayName("UIR-ROUND-02")
    @TestPropertySource(properties = "real.public.enabled=true")
    class Bots {
        @Test
        @DisplayName("UIR-ROUND-02 freezes the joined count at open and starts exactly 10000 minus R bots once")
        void usesFrozenCount() {
            tick(SLOT);
            long round = firstRound();
            db.update("INSERT INTO real_room_entries (room_id, user_id) VALUES (?, ?)",
                    round, createUser("scheduler@example.test"));
            tick(SLOT.plusSeconds(1800));
            tick(SLOT.plusSeconds(1801));
            assertFrozen(round, 1, 9999);
            var event = events.stream(PublicRoundOpened.class).findFirst().orElseThrow();
            ReflectionTestUtils.invokeMethod(context.getBean("realBotSimulator"), "tick", SLOT.plusSeconds(1801));
            assertThat(redis.opsForZSet().size(QueueRedisKeys.waiting(event.concertId()))).isPositive();
        }

        @Test
        @DisplayName("UIR-ROUND-02 starts 10000 bots when nobody joined")
        void startsAllBots() {
            tick(SLOT);
            long round = firstRound();
            tick(SLOT.plusSeconds(1800));
            assertFrozen(round, 0, 10000);
        }

        @Test
        @DisplayName("UIR-ROUND-02 starts no bots when the real count reaches or exceeds 10000")
        void clampsBotsToZero() {
            tick(SLOT);
            long round = firstRound();
            db.update("""
                    WITH participants AS (
                        INSERT INTO users (email, password, name, role, created_at, updated_at)
                        SELECT 'member' || i || '@example.test', '!', 'Member', 'USER', now(), now()
                        FROM generate_series(1, 10001) AS i
                        RETURNING id
                    )
                    INSERT INTO real_room_entries (room_id, user_id) SELECT ?, id FROM participants
                    """, round);
            tick(SLOT.plusSeconds(1800));
            assertFrozen(round, 10001, 0);
        }
    }

    // Releasing a usingDbTime lock stores the DB clock in lock_until. When that clock steps back (Docker Desktop VM),
    // the released lock stays in the future and the next direct tick is skipped without error (#336).
    private void tick(Instant now) {
        releaseRoundLock();
        context.getBean(RealRoundScheduler.class).tick(now);
    }

    private void releaseRoundLock() {
        db.update("UPDATE shedlock SET lock_until = TIMESTAMP '2000-01-01' WHERE name = 'real-public-rounds'");
    }

    private long firstRound() {
        return db.queryForObject("SELECT id FROM real_rooms ORDER BY slot_start LIMIT 1", Long.class);
    }

    private void assertFrozen(long round, int real, int bots) {
        assertThat(db.queryForMap("SELECT real_count, bot_count, status FROM real_rooms WHERE id = ?", round))
                .containsEntry("real_count", real).containsEntry("bot_count", bots).containsEntry("status", "OPEN");
        assertThat(events.stream(PublicRoundOpened.class).map(PublicRoundOpened::botCount).toList())
                .isEqualTo(bots == 0 ? List.of() : List.of(bots));
    }
}
