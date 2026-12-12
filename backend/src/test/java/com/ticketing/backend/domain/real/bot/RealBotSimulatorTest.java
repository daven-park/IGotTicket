package com.ticketing.backend.domain.real.bot;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.service.BookingService;
import com.ticketing.backend.domain.booking.service.SeatReservationService;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.global.exception.BookingConflictException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;

@DisplayName("UIR-REAL-04")
class RealBotSimulatorTest extends RealModeTestSupport {

    @Autowired RealBotRoomStore store;
    @Autowired MeterRegistry metrics;
    @Autowired QueueService queue;
    @Autowired QueueAdmissionScheduler admission;
    @Autowired BookingService bookings;
    @Autowired StringRedisTemplate redis;
    @MockitoSpyBean SeatReservationService reservations;

    private RealBotSimulator simulator;

    @BeforeEach
    void createSimulator() {
        simulator = new RealBotSimulator(store, queue, bookings, redis, metrics);
    }

    @Test
    @DisplayName("UIR-REAL-04 봇과 사용자가 같은 좌석을 노려도 한 건만 확정된다")
    void sameSeat_userAndBotRace_onlyOneConfirmed() throws Exception {
        long bot = createBot(1);
        Room room = createRoomWithInventory(1);
        var principal = AuthenticatedUser.fromClaims(room.owner(), "owner@example.test", "USER");
        var owner = UsernamePasswordAuthenticationToken.authenticated(principal, null, principal.getAuthorities());
        var entered = queue.enter(owner, new QueueEnterRequest(room.concert(), "owner"));
        long seat = db.queryForObject("SELECT min(id) FROM seats WHERE concert_id = ?", Long.class, room.concert());
        var request = new BookingCreateRequest(room.concert(), seat);

        simulator.tick(room.opens().plusSeconds(2));
        admission.processQueues();
        assertThat(redis.opsForSet().members(QueueRedisKeys.active(room.concert())))
                .contains(entered.uuid().toString(),
                        redis.opsForValue().get(QueueRedisKeys.userConcertSession(bot, room.concert())));
        String token = queue.issueToken(owner, entered.uuid(), "owner").token();
        var ownerAdmission = new QueueAdmission(entered.uuid(), room.owner(), room.concert(), token);

        CountDownLatch competing = new CountDownLatch(2);
        doAnswer(invocation -> {
            competing.countDown();
            assertThat(competing.await(10, TimeUnit.SECONDS)).isTrue();
            return invocation.callRealMethod();
        }).when(reservations).tryReserve(eq(seat), anyLong());

        try (var executor = Executors.newFixedThreadPool(2)) {
            var botAttempt = executor.submit(() -> {
                simulator.tick(room.opens().plusSeconds(3));
                return null;
            });
            var userAttempt = executor.submit(() -> {
                try {
                    bookings.createBooking(owner, request, ownerAdmission);
                } catch (BookingConflictException expected) {
                    // Either contender can win the same Redis and DB reservation path.
                }
            });
            botAttempt.get(15, TimeUnit.SECONDS);
            userAttempt.get(15, TimeUnit.SECONDS);
        }

        assertThat(competing.getCount()).isZero();
        assertThat(db.queryForObject("""
                SELECT count(*) FROM bookings WHERE seat_id = ? AND status = 'CONFIRMED'
                """, Long.class, seat)).isEqualTo(1);
    }

    @Test
    @DisplayName("UIR-REAL-04 봇 예매는 좌석 수를 넘지 않고 큐 전용 봇은 매진 시 나간다")
    void soldOut_cleansQueueAndNeverOverbooks() throws Exception {
        long bot = createBot(1);
        long botTwo = createBot(2);
        Room room = createRoomWithInventory(2);

        simulator.tick(room.opens().minusMillis(1));
        assertThat(redis.opsForValue().get(QueueRedisKeys.sequence(room.concert()))).isNull();
        simulator.tick(room.opens().plusSeconds(2));
        String queueOnly = redis.opsForValue().get(QueueRedisKeys.userConcertSession(-3L, room.concert()));
        assertThat(queueOnly).isNotNull();
        assertThat(redis.opsForValue().get(QueueRedisKeys.userConcertSession(bot, room.concert()))).isNotNull();
        assertThat(confirmed(room)).isZero();
        long entered = Long.parseLong(redis.opsForValue().get(QueueRedisKeys.sequence(room.concert())));
        assertThat(entered).isBetween(3L, 999L);

        admission.processQueues();
        simulator.tick(room.opens().plusSeconds(3));
        assertThat(confirmed(room)).isEqualTo(2);
        assertThat(redis.hasKey(QueueRedisKeys.session(UUID.fromString(queueOnly)))).isFalse();

        for (int tick = 0; tick < 10; tick++) {
            simulator.tick(room.opens().plusSeconds(120).plusMillis(tick * 25L));
        }
        simulator.tick(room.opens().plusSeconds(121));
        assertThat(confirmed(room)).isEqualTo(2);
        assertThat(db.queryForList("SELECT user_id FROM bookings WHERE concert_id = ?", Long.class, room.concert()))
                .containsExactlyInAnyOrder(bot, botTwo);
        assertThat(redis.opsForValue().get(QueueRedisKeys.sequence(room.concert()))).isEqualTo("1000");
        assertThat(redis.opsForZSet().size(QueueRedisKeys.waiting(room.concert()))).isZero();
        assertThat(redis.opsForSet().size(QueueRedisKeys.active(room.concert()))).isZero();
        assertThat(db.queryForObject("SELECT count(*) FROM real_room_entries WHERE room_id = ?",
                Long.class, room.id())).isZero();
    }

    @Test
    @DisplayName("UIR-REAL-04 expiry stops future clicks and removes queued bots")
    void expiredRoom_cleansExistingSessionsAndStopsClicks() throws Exception {
        createBot(1);
        Room room = createRoomWithInventory(1);
        simulator.tick(room.opens().plusSeconds(2));
        String entered = redis.opsForValue().get(QueueRedisKeys.sequence(room.concert()));
        assertThat(entered).isNotNull();

        simulator.tick(room.opens().plusSeconds(1800));

        assertThat(redis.opsForValue().get(QueueRedisKeys.sequence(room.concert()))).isEqualTo(entered);
        assertThat(redis.opsForZSet().size(QueueRedisKeys.waiting(room.concert()))).isZero();
        assertThat(confirmed(room)).isZero();
    }

    @Test
    @DisplayName("UIR-REAL-04 next wake-up follows the first seeded click deadline")
    void nextWakeUp_usesSeededClickDeadline() throws Exception {
        createBot(1);
        Room room = createRoomWithInventory(1);
        db.update("UPDATE real_rooms SET seed = ? WHERE id = ?", 42L, room.id());
        Instant firstClick = room.opens().plusMillis(ClickRank.clickTimes(42L, 1000)[0]);

        Instant deadline = simulator.tick(room.opens().minusMillis(1));
        assertThat(deadline).isEqualTo(firstClick);
        simulator.tick(firstClick.minusNanos(1));
        assertThat(redis.opsForValue().get(QueueRedisKeys.sequence(room.concert()))).isNull();

        simulator.tick(firstClick);
        assertThat(redis.opsForValue().get(QueueRedisKeys.sequence(room.concert()))).isNotNull();
    }

    private long createBot(int number) {
        return db.queryForObject("""
                INSERT INTO users (email, password, name, role, created_at, updated_at)
                VALUES (?, '!', 'Test Bot', 'BOT', now(), now()) RETURNING id
                """, Long.class, "bot-" + number + "@example.test");
    }

    private Room createRoomWithInventory(int available) throws Exception {
        long owner = createUser("owner@example.test");
        var created = createRoom(owner);
        long id = created.get("roomId").asLong();
        long concert = created.get("concertId").asLong();
        Instant opens = Instant.now().minusSeconds(10).truncatedTo(ChronoUnit.MILLIS);
        setRoomTimes(id, opens, opens.plusSeconds(1800));
        db.update("""
                UPDATE seats SET status = 'SOLD' WHERE concert_id = ?
                  AND id NOT IN (SELECT id FROM seats WHERE concert_id = ? ORDER BY id LIMIT ?)
                """, concert, concert, available);
        db.update("UPDATE concerts SET available_seats = ? WHERE id = ?", available, concert);
        return new Room(owner, id, concert, opens);
    }

    private long confirmed(Room room) {
        return db.queryForObject("""
                SELECT count(*) FROM bookings WHERE concert_id = ? AND status = 'CONFIRMED'
                """, Long.class, room.concert());
    }

    private record Room(long owner, long id, long concert, Instant opens) {
    }
}
