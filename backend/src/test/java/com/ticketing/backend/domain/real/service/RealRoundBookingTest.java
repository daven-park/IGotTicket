package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.real.PublicRoundTestSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.web.servlet.ResultActions;

import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@DisplayName("UIR-ROUND-03")
class RealRoundBookingTest extends RoundBookingSupport {

    @Autowired RealRoundLifecycle lifecycle;

    @Test
    @DisplayName("UIR-ROUND-03 records results per participant without closing the public round")
    void booksPerParticipant() throws Exception {
        long nonmember = createUser("nonmember@example.test");
        book(nonmember, firstSeat).andExpect(status().isNotFound());
        book(first, firstSeat).andExpect(status().isCreated());
        result(first).andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                .andExpect(jsonPath("$.data.clickMs").value(100));
        book(second, firstSeat).andExpect(status().isConflict());
        result(second).andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"));
        assertOpen();
        book(second, firstSeat + 1).andExpect(status().isCreated());
        result(second).andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                .andExpect(jsonPath("$.data.clickMs").value(200));
        assertOpen();
    }

    @Test
    @DisplayName("closes the round when the last seat is secured")
    void closesOnLastSale() throws Exception {
        db.update("UPDATE seats SET status = 'SOLD' WHERE concert_id = ? AND id <> ?", concert, firstSeat);
        db.update("UPDATE concerts SET available_seats = 1 WHERE id = ?", concert);

        book(first, firstSeat).andExpect(status().isCreated());
        result(first).andExpect(jsonPath("$.data.outcome").value("SUCCESS"));
        book(second, firstSeat).andExpect(status().isGone())
                .andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));
        assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, round))
                .isEqualTo("CLOSED");
    }

    @Test
    @DisplayName("reports sold out to both participants after one attempts booking a sold-out round")
    void reportsSoldOutToBothParticipants() throws Exception {
        db.update("UPDATE seats SET status = 'SOLD' WHERE concert_id = ?", concert);
        db.update("UPDATE concerts SET available_seats = 0, status = 'SOLD_OUT' WHERE id = ?", concert);

        book(first, firstSeat).andExpect(status().isConflict());
        result(first).andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"));
        result(second).andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"));
        book(second, firstSeat).andExpect(status().isGone());
    }

    @Test
    @DisplayName("UIR-ROUND-04 reports sold out to participants without a seat once the round closes sold out")
    void reportsSoldOutWithoutBookingAttempt() throws Exception {
        db.update("UPDATE seats SET status = 'SOLD' WHERE concert_id = ? AND id <> ?", concert, firstSeat);
        db.update("UPDATE concerts SET available_seats = 1 WHERE id = ?", concert);

        result(second).andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"));
        book(first, firstSeat).andExpect(status().isCreated());

        result(first).andExpect(jsonPath("$.data.outcome").value("SUCCESS"));
        result(second).andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"));
    }

    @Test
    @DisplayName("UIR-ROUND-04 reports not finished when the round expires with seats left")
    void reportsNotFinishedOnExpiryWithSeatsLeft() throws Exception {
        Instant now = Instant.now();
        setRoomTimes(round, now.minusSeconds(1801), now.minusSeconds(1));
        lifecycle.refresh(now, now);

        assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, round))
                .isEqualTo("CLOSED");
        result(second).andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"));
    }
}

abstract class RoundBookingSupport extends PublicRoundTestSupport {

    @Autowired StringRedisTemplate redis;

    long first;
    long second;
    long round;
    long concert;
    long firstSeat;

    @BeforeEach
    void createRound() throws Exception {
        first = createUser("first@example.test");
        second = createUser("second@example.test");
        var created = publicRound(first, Instant.now().minusSeconds(10));
        round = created.get("roomId").asLong();
        concert = created.get("concertId").asLong();
        firstSeat = db.queryForObject("SELECT min(id) FROM seats WHERE concert_id = ?", Long.class, concert);
        db.update("""
                INSERT INTO real_room_entries (room_id, user_id, click_ms, queue_position, queue_total)
                VALUES (?, ?, 100, 1, 10000), (?, ?, 200, 2, 10000)
                """, round, first, round, second);
        open(round, 2);
    }

    ResultActions book(long user, long seat) throws Exception {
        UUID uuid = UUID.randomUUID();
        String token = UUID.randomUUID().toString();
        redis.opsForValue().set(QueueRedisKeys.token(token), uuid.toString());
        redis.opsForHash().putAll(QueueRedisKeys.session(uuid), Map.of(
                "userId", Long.toString(user), "concertId", Long.toString(concert),
                "status", "READY", "admissionToken", token));
        return mvc.perform(as(post("/api/bookings"), user).contentType("application/json")
                .header("X-Queue-Token", token)
                .content("""
                        {"concertId":%d,"seatId":%d}
                        """.formatted(concert, seat)));
    }

    ResultActions result(long user) throws Exception {
        return mvc.perform(as(get(ROOMS + "/" + round + "/result"), user)).andExpect(status().isOk());
    }

    void assertOpen() {
        assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, round))
                .isEqualTo("OPEN");
    }
}
