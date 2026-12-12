package com.ticketing.backend.domain.real;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

public abstract class RealModeTestSupport extends IntegrationTestSupport {

    protected static final String ROOMS = "/api/real/rooms";
    protected static final String TEMPLATES = "/api/real/templates";
    protected static final String VALID_REQUEST = """
            {"templateId":"last-train","seatCount":300,"botCount":1000,"waitMinutes":1}
            """;

    @Autowired protected MockMvc mvc;
    @Autowired protected JdbcTemplate db;
    @Autowired JwtUtil jwt;

    protected long createUser(String email) {
        return db.queryForObject("""
                INSERT INTO users (email, password, name, role, created_at, updated_at)
                VALUES (?, '!', 'Test Member', 'USER', now(), now()) RETURNING id
                """, Long.class, email);
    }

    protected MockHttpServletRequestBuilder as(MockHttpServletRequestBuilder request, long userId) {
        return authenticatedAs(request, userId, "USER");
    }

    protected MockHttpServletRequestBuilder authenticatedAs(
            MockHttpServletRequestBuilder request, long userId, String role) {
        return request.header("Authorization",
                "Bearer " + jwt.createAccessToken(userId, "member@example.test", role));
    }

    protected MockHttpServletRequestBuilder createRequest(String json) {
        return post(ROOMS).contentType("application/json").content(json);
    }

    protected JsonNode createRoom(long owner) throws Exception {
        return createRoom(owner, VALID_REQUEST);
    }

    protected JsonNode createRoom(long owner, String request) throws Exception {
        String response = mvc.perform(as(createRequest(request), owner))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return new ObjectMapper().readTree(response).get("data");
    }

    protected void setRoomTimes(long roomId, Instant opens, Instant expires) {
        db.update("UPDATE real_rooms SET open_at = ?, expires_at = ?, created_at = ? WHERE id = ?",
                utc(opens), utc(expires), utc(opens.minusSeconds(60)), roomId);
    }

    protected long recordBooking(JsonNode room, long userId) {
        long concertId = room.get("concertId").asLong();
        long seat = db.queryForObject("SELECT min(id) FROM seats WHERE concert_id = ?", Long.class, concertId);
        db.update("UPDATE seats SET status = 'SOLD' WHERE id = ?", seat);
        db.update("UPDATE concerts SET available_seats = available_seats - 1 WHERE id = ?", concertId);
        Instant bookedAt = Instant.parse(room.get("openAt").asText()).plusMillis(1250);
        db.update("""
                INSERT INTO bookings (user_id, concert_id, seat_id, status, total_price, booked_at)
                VALUES (?, ?, ?, 'CONFIRMED', 165000, ?)
                """, userId, concertId, seat, utc(bookedAt).toLocalDateTime());
        db.update("""
                INSERT INTO real_room_entries
                    (room_id, user_id, click_ms, queue_position, queue_total, booked_seat_id, booked_at)
                VALUES (?, ?, 214, 17, 1001, ?, ?)
                ON CONFLICT (room_id, user_id) DO UPDATE
                SET booked_seat_id = EXCLUDED.booked_seat_id, booked_at = EXCLUDED.booked_at
                """, room.get("roomId").asLong(), userId, seat, utc(bookedAt));
        return seat;
    }

    private OffsetDateTime utc(Instant instant) {
        return instant.atOffset(ZoneOffset.UTC);
    }
}
