package com.ticketing.backend.domain.points;

import com.fasterxml.jackson.databind.JsonNode;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import com.ticketing.backend.domain.real.service.RealRoomStateService;
import com.ticketing.backend.domain.real.service.RealRoundLifecycle;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.bean.override.convention.TestBean;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-PT-03, UIR-PT-04")
class RealPointsIntegrationTest extends PointsTestSupport {

    @Autowired StringRedisTemplate redis;
    @Autowired RealRoundLifecycle lifecycle;
    @Autowired RealRoomStateService roomState;
    @Autowired RealRoomRepository rooms;
    @Autowired SeatRepository seats;
    @Autowired TransactionTemplate transactions;
    @TestBean(methodName = "fixedRealClock", enforceOverride = true) Clock realClock;

    static Clock fixedRealClock() {
        return Clock.fixed(MIDNIGHT.minusSeconds(1), ZoneOffset.UTC);
    }

    @ParameterizedTest
    @CsvSource({"10,1000,174", "11,1000,116", "100,1000,116", "101,1000,81",
            "300,1000,81", "301,1000,58", "1,3000,225"})
    @DisplayName("UIR-PT-03 applies personal rank thresholds and floors the difficulty multiplier and grant")
    void paysPersonalRankAndDifficulty(int position, int bots, int amount) throws Exception {
        long user = member();
        var room = personal(user, position, bots);
        book(room, user).andExpect(status().isCreated());
        result(room, user).andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                .andExpect(jsonPath("$.data.pointsGranted").value(amount));
        assertThat(amounts(user)).containsExactly(amount);
    }

    @Test
    @DisplayName("UIR-PT-03 pays only the first five personal successes per KST day")
    void capsPersonalSuccessesAndDoesNotPayAZeroGrantLater() throws Exception {
        long user = member();
        for (int i = 0; i < 5; i++) {
            var room = personal(user, 1, 1000);
            book(room, user).andExpect(status().isCreated());
            result(room, user).andExpect(jsonPath("$.data.pointsGranted").value(174));
        }
        var capped = personal(user, 1, 1000);
        book(capped, user).andExpect(status().isCreated());
        result(capped, user).andExpect(jsonPath("$.data.pointsGranted").value(0));
        time(MIDNIGHT);
        finish(capped, user);
        result(capped, user).andExpect(jsonPath("$.data.pointsGranted").value(0));
        var nextDay = personal(user, 1, 1000);
        book(nextDay, user).andExpect(status().isCreated());
        result(nextDay, user).andExpect(jsonPath("$.data.pointsGranted").value(174));
        assertThat(amounts(user)).hasSize(6).containsOnly(174);
    }

    @Test
    @DisplayName("UIR-PT-03 pays public success and adds participation points at round closure")
    void addsJoinPointsToPublicSuccess() throws Exception {
        long first = member();
        long last = member();
        long missed = member();
        var room = round(first);
        queue(room, first, 500, 1);
        queue(room, last, 1, 1);
        queue(room, missed, 10000, 1);
        open(id(room), 3);
        db.update("UPDATE concerts SET available_seats = 2 WHERE id = ?", concert(room));

        book(room, first).andExpect(status().isCreated());
        result(room, first).andExpect(jsonPath("$.data.pointsGranted").value(200));
        result(room, missed).andExpect(jsonPath("$.data.pointsGranted").value(0));
        book(room, last, firstSeat(room) + 1).andExpect(status().isCreated());
        result(room, first).andExpect(jsonPath("$.data.pointsGranted").value(210));
        result(room, last).andExpect(jsonPath("$.data.pointsGranted").value(310));
        result(room, missed).andExpect(jsonPath("$.data.pointsGranted").value(10));
        assertThat(amounts(first)).containsExactly(200, 10);
    }

    @Test
    @DisplayName("UIR-PT-03 pays joined users without seats or queue entries when the round closes")
    void paysRegisteredUsersAtExpiration() throws Exception {
        long user = member();
        var room = round(user);
        participant(id(room), user);

        expire(room);
        expire(room);
        result(room, user).andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"))
                .andExpect(jsonPath("$.data.pointsGranted").value(10));
        assertThat(amounts(user)).containsExactly(10);
    }

    @Test
    @DisplayName("UIR-PT-03 excludes BOT accounts and returns zero when no grant exists")
    void excludesBotsFromAllSources() throws Exception {
        long owner = member();
        long bot = member();
        db.update("UPDATE users SET role = 'BOT' WHERE id = ?", bot);
        mvc.perform(authenticatedAs(post("/api/practice/results"), bot, "BOT").contentType("application/json")
                        .content("""
                                {"mode":"challenge","siteId":"basic","reachedRound":4,"totalMs":1000}
                                """))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.data.pointsGranted").value(0));

        var personal = personal(bot, 1, 1000);
        finish(personal, bot);
        result(personal, bot).andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                .andExpect(jsonPath("$.data.pointsGranted").value(0));

        var round = round(owner);
        queue(round, bot, 1, 10000);
        open(id(round), 1);
        finish(round, bot);
        assertThat(amounts(bot)).isEmpty();
        expire(round);
        result(round, bot).andExpect(jsonPath("$.data.pointsGranted").value(0));
        assertThat(amounts(bot)).isEmpty();
    }

    @Test
    @DisplayName("UIR-PT-04 rolls back a real success with its grant and pays once on retry")
    void rollsBackBookingAndSuccessOnGrantFailure() throws Exception {
        long user = member();
        var room = personal(user, 1, 1000);
        rejectGrants("REAL_PERSONAL");
        try {
            book(room, user).andExpect(status().isInternalServerError());
            result(room, user).andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"));
            assertThat(roomStatus(room)).isEqualTo("WAITING");
            assertThat(db.queryForObject("SELECT count(*) FROM bookings WHERE concert_id = ?", Integer.class,
                    concert(room))).isZero();
            assertThat(db.queryForObject("SELECT available_seats FROM concerts WHERE id = ?", Integer.class,
                    concert(room))).isEqualTo(300);
            assertThat(amounts(user)).isEmpty();
        } finally {
            allowGrants();
        }
        book(room, user).andExpect(status().isCreated());
        time(MIDNIGHT);
        finish(room, user);
        result(room, user).andExpect(jsonPath("$.data.pointsGranted").value(174));
        assertThat(amounts(user)).containsExactly(174);
    }

    @Test
    @DisplayName("UIR-PT-04 rolls back public closure with its join grants and pays once on retry")
    void rollsBackPublicClosureOnGrantFailure() throws Exception {
        long first = member();
        long second = member();
        var room = round(first);
        queue(room, first, 1, 10000);
        participant(id(room), second);
        open(id(room), 2);
        db.update("UPDATE concerts SET available_seats = 0, status = 'SOLD_OUT' WHERE id = ?", concert(room));

        rejectGrants("REAL_PUBLIC_JOIN");
        try {
            assertThatThrownBy(() -> roomState.closeIfSoldOut(concert(room), first))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThat(roomStatus(room)).isEqualTo("OPEN");
            assertThat(amounts(first)).isEmpty();
            assertThat(amounts(second)).isEmpty();
            result(room, first).andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"));
        } finally {
            allowGrants();
        }
        concurrently(List.of(() -> roomState.closeIfSoldOut(concert(room), first),
                () -> roomState.closeIfSoldOut(concert(room), second)));
        assertThat(roomStatus(room)).isEqualTo("CLOSED");
        assertThat(amounts(first)).containsExactly(10);
        assertThat(amounts(second)).containsExactly(10);
        result(room, first).andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"));
        result(room, second).andExpect(jsonPath("$.data.pointsGranted").value(10));
    }

    @Test
    @DisplayName("UIR-PT-04 enforces the personal cap across concurrent grants")
    void serializesPersonalCapAcrossRoomLocks() throws Exception {
        long user = member();
        List<Callable<Void>> successes = new ArrayList<>();
        for (int i = 0; i < 7; i++) {
            var room = personal(user, 1, 1000);
            // Prepare distinct room locks without violating the one-active-room index.
            db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id = ?", id(room));
            successes.add(() -> {
                finish(room, user);
                return null;
            });
        }
        concurrently(successes);
        assertThat(amounts(user)).hasSize(5).containsOnly(174);
        assertThat(db.queryForObject("SELECT count(*) FROM real_room_entries WHERE booked_at IS NOT NULL",
                Integer.class)).isEqualTo(7);
    }

    @Test
    @DisplayName("UIR-MK-23 reports real points granted for the room by ledger source type")
    void reportsRoomGrantsBySource() throws Exception {
        long user = member();
        var personal = personal(user, 1, 1000);
        result(personal, user).andExpect(jsonPath("$.data.pointsBySource.REAL_PERSONAL").value(0));
        book(personal, user).andExpect(status().isCreated());
        result(personal, user).andExpect(jsonPath("$.data.pointsGranted").value(174))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PERSONAL").value(174))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PUBLIC_SUCCESS").value(0))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PUBLIC_JOIN").value(0));

        var room = round(user);
        long other = member();
        queue(room, user, 500, 1);
        participant(id(room), other);
        open(id(room), 2);
        book(room, user).andExpect(status().isCreated());
        insertGrant(user, 100, "BET_WIN", "bet:win:" + id(room), MIDNIGHT);
        expire(room);
        result(room, user).andExpect(jsonPath("$.data.pointsGranted").value(210))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PERSONAL").value(0))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PUBLIC_SUCCESS").value(200))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PUBLIC_JOIN").value(10))
                .andExpect(jsonPath("$.data.pointsBySource.BET_WIN").doesNotExist());
        result(room, other).andExpect(jsonPath("$.data.pointsGranted").value(10))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PUBLIC_SUCCESS").value(0))
                .andExpect(jsonPath("$.data.pointsBySource.REAL_PUBLIC_JOIN").value(10));
    }

    private long member() {
        return createUser(UUID.randomUUID() + "@example.test");
    }

    private JsonNode personal(long user, int position, int bots) throws Exception {
        var room = createRoom(user, VALID_REQUEST.replace("\"botCount\":1000", "\"botCount\":" + bots));
        Instant now = realClock.instant();
        setRoomTimes(id(room), now.minusSeconds(5), now.plusSeconds(1800));
        queue(room, user, position, Math.max(position, 20));
        return room;
    }

    private JsonNode round(long owner) throws Exception {
        return publicRound(owner, realClock.instant().minusSeconds(10));
    }

    private void expire(JsonNode room) {
        Instant now = realClock.instant();
        db.update("UPDATE real_rooms SET expires_at = ? WHERE id = ?", utc(now.minusSeconds(1)), id(room));
        Instant slot = db.queryForObject("SELECT slot_start FROM real_rooms WHERE id = ?", java.time.OffsetDateTime.class,
                id(room)).toInstant();
        lifecycle.refresh(now, slot);
    }

    private void queue(JsonNode room, long user, int position, int waiting) {
        db.update("""
                INSERT INTO real_room_entries (room_id, user_id, click_ms, queue_position, queue_total)
                VALUES (?, ?, 100, ?, ?)
                """, id(room), user, position, Math.max(position, waiting));
    }

    private void finish(JsonNode room, long user) {
        long seat = firstSeat(room);
        transactions.executeWithoutResult(status -> {
            var locked = rooms.findOwnedRoomForUpdate(concert(room), user)
                    .or(() -> rooms.lockPublicRound(id(room))).orElseThrow();
            roomState.finishBooking(locked, user, seats.getReferenceById(seat), realClock.instant());
        });
    }

    private ResultActions book(JsonNode room, long user) throws Exception {
        return book(room, user, firstSeat(room));
    }

    private ResultActions book(JsonNode room, long user, long seat) throws Exception {
        UUID session = UUID.randomUUID();
        String token = UUID.randomUUID().toString();
        redis.opsForValue().set(QueueRedisKeys.token(token), session.toString());
        redis.opsForHash().putAll(QueueRedisKeys.session(session), Map.of(
                "userId", Long.toString(user), "concertId", Long.toString(concert(room)),
                "status", "READY", "admissionToken", token));
        return mvc.perform(as(post("/api/bookings"), user).contentType("application/json")
                .header("X-Queue-Token", token)
                .content("""
                        {"concertId":%d,"seatId":%d}
                        """.formatted(concert(room), seat)));
    }

    private ResultActions result(JsonNode room, long user) throws Exception {
        return mvc.perform(as(get(ROOMS + "/" + id(room) + "/result"), user)).andExpect(status().isOk());
    }

    private long id(JsonNode room) {
        return room.path("roomId").asLong();
    }

    private long concert(JsonNode room) {
        return room.path("concertId").asLong();
    }

    private long firstSeat(JsonNode room) {
        return db.queryForObject("SELECT min(id) FROM seats WHERE concert_id = ?", Long.class, concert(room));
    }

    private String roomStatus(JsonNode room) {
        return db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, id(room));
    }
}
