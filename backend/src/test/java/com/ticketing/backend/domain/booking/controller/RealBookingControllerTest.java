package com.ticketing.backend.domain.booking.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.real.RealModeTestSupport;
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
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class RealBookingControllerTest extends RealModeTestSupport {

    @Autowired StringRedisTemplate redis;

    private long owner;
    private long room;
    private long concert;
    private long seat;
    private JsonNode created;
    private Instant openAt;

    @BeforeEach
    void createRealConcert() throws Exception {
        owner = createUser("booking-owner@example.test");
        created = createRoom(owner);
        room = created.get("roomId").asLong();
        concert = created.get("concertId").asLong();
        seat = db.queryForObject("SELECT min(id) FROM seats WHERE concert_id = ?", Long.class, concert);
        openAt = Instant.now().minusSeconds(60);
        setRoomTimes(room, openAt, openAt.plusSeconds(1800));
    }

    @Test
    @DisplayName("UIR-REAL-11 대기열에 여유가 있어도 실전 예매에는 토큰이 필요하다")
    void booking_withoutToken_returnsForbidden() throws Exception {
        book(owner, null).andExpect(status().isForbidden());
        assertNoBooking();
    }

    @Test
    @DisplayName("UIR-REAL-11 방 소유자만 실전 예매를 할 수 있다")
    void booking_otherUserWithValidToken_returnsNotFound() throws Exception {
        long other = createUser("booking-other@example.test");
        book(other, readyToken(other)).andExpect(status().isNotFound());
        assertNoBooking();
    }

    @Test
    @DisplayName("UIR-REAL-11 닫히거나 만료된 방은 유효한 토큰으로 예매해도 410 REAL_ROOM_CLOSED를 반환한다")
    void booking_closedOrExpiredWithValidToken_returnsGone() throws Exception {
        setRoomTimes(room, openAt.minusSeconds(1800), openAt);
        book(owner, readyToken(owner)).andExpect(status().isGone())
                .andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));

        setRoomTimes(room, openAt, openAt.plusSeconds(1800));
        db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id = ?", room);
        book(owner, readyToken(owner)).andExpect(status().isGone())
                .andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));
        assertNoBooking();
    }

    @Test
    @DisplayName("UIR-REAL-11 실전 예매 취소는 409 REAL_BOOKING_FINAL이고 예매와 좌석을 유지한다")
    void cancel_realBooking_returnsConflict() throws Exception {
        recordBooking(created, owner);
        long booking = db.queryForObject("SELECT id FROM bookings WHERE user_id = ?", Long.class, owner);

        mvc.perform(as(delete("/api/bookings/{id}", booking), owner)).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("REAL_BOOKING_FINAL"));

        assertThat(db.queryForObject("SELECT status FROM bookings WHERE id = ?", String.class, booking))
                .isEqualTo("CONFIRMED");
        assertThat(db.queryForObject("SELECT status FROM seats WHERE id = ?", String.class, seat)).isEqualTo("SOLD");
    }

    @Test
    @DisplayName("Owner booking attempt closes a sold-out REAL room")
    void booking_zeroAvailableSeats_closesRoom() throws Exception {
        db.update("UPDATE seats SET status = 'SOLD' WHERE concert_id = ?", concert);
        db.update("UPDATE concerts SET available_seats = 0 WHERE id = ?", concert);

        book(owner, readyToken(owner)).andExpect(status().isConflict());

        assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, room))
                .isEqualTo("CLOSED");
        assertNoBooking();
    }

    @Test
    @DisplayName("A seat conflict leaves the REAL room open while seats remain")
    void booking_oneSoldSeat_leavesRoomOpen() throws Exception {
        db.update("UPDATE seats SET status = 'SOLD' WHERE id = ?", seat);
        db.update("UPDATE concerts SET available_seats = available_seats - 1 WHERE id = ?", concert);

        book(owner, readyToken(owner)).andExpect(status().isConflict());

        assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, room))
                .isNotEqualTo("CLOSED");
        assertNoBooking();
    }

    @Test
    @DisplayName("Booking an unknown concert without a token returns 404")
    void booking_unknownConcert_returnsNotFound() throws Exception {
        mvc.perform(as(post("/api/bookings"), owner).contentType("application/json")
                        .content("""
                                {"concertId":%d,"seatId":%d}
                                """.formatted(Long.MAX_VALUE, seat)))
                .andExpect(status().isNotFound());
        assertNoBooking();
    }

    private void assertNoBooking() {
        assertThat(db.queryForObject("SELECT count(*) FROM bookings WHERE concert_id = ?", Long.class, concert))
                .isZero();
    }

    private ResultActions book(long user, String token) throws Exception {
        var request = as(post("/api/bookings"), user).contentType("application/json")
                .content("""
                        {"concertId":%d,"seatId":%d}
                        """.formatted(concert, seat));
        if (token != null) {
            request.header("X-Queue-Token", token);
        }
        return mvc.perform(request);
    }

    private String readyToken(long user) {
        UUID uuid = UUID.randomUUID();
        String token = UUID.randomUUID().toString();
        redis.opsForValue().set(QueueRedisKeys.token(token), uuid.toString());
        redis.opsForHash().putAll(QueueRedisKeys.session(uuid), Map.of(
                "userId", Long.toString(user), "concertId", Long.toString(concert),
                "status", "READY", "admissionToken", token));
        return token;
    }
}
