package com.ticketing.backend.domain.real;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.test.context.TestPropertySource;

import java.time.Instant;
import java.time.ZoneOffset;

@TestPropertySource(properties = "real.public.enabled=true")
public abstract class PublicRoundTestSupport extends RealModeTestSupport {

    protected static final String ROUNDS = "/api/real/rounds";

    protected JsonNode publicRound(long owner, Instant opens) throws Exception {
        JsonNode room = createRoom(owner, VALID_REQUEST.replace("300,", "500,"));
        long id = room.get("roomId").asLong();
        setRoomTimes(id, opens, opens.plusSeconds(1800));
        db.update("""
                UPDATE real_rooms
                SET mode = 'PUBLIC', user_id = NULL, slot_start = created_at,
                    seat_count = 500, bot_count = 0
                WHERE id = ?
                """, id);
        return room;
    }

    protected void participant(long round, long user) {
        db.update("INSERT INTO real_room_entries (room_id, user_id) VALUES (?, ?)", round, user);
    }

    protected void open(long round, int count) {
        db.update("UPDATE real_rooms SET status = 'OPEN', real_count = ?, bot_count = ? WHERE id = ?",
                count, Math.max(0, 10000 - count), round);
    }

    protected void secure(long round, long user, long concert, Instant openAt, int click, int total) {
        db.update("""
                UPDATE real_room_entries
                SET click_ms = ?, queue_position = 1, queue_total = 10000,
                    booked_seat_id = (SELECT min(id) FROM seats WHERE concert_id = ?), booked_at = ?
                WHERE room_id = ? AND user_id = ?
                """, click, concert, openAt.plusMillis(total).atOffset(ZoneOffset.UTC), round, user);
    }
}
