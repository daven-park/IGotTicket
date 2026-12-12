package com.ticketing.backend.domain.real.bot;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

@Repository
class RealBotRoomStore {

    private final JdbcTemplate db;

    RealBotRoomStore(JdbcTemplate db) {
        this.db = db;
    }

    List<Room> findStartingRooms(Instant now) {
        return db.query("""
                SELECT id, concert_id, seat_count, bot_count, seed, open_at
                FROM real_rooms
                WHERE mode = 'PERSONAL' AND status IN ('WAITING', 'OPEN') AND open_at > ? AND open_at <= ? AND expires_at > ?
                ORDER BY open_at, id
                """, (row, index) -> new Room(row.getLong("id"), row.getLong("concert_id"),
                        row.getInt("seat_count"), row.getInt("bot_count"), row.getLong("seed"),
                        row.getTimestamp("open_at").toInstant()),
                now.minusSeconds(ClickRank.W).atOffset(ZoneOffset.UTC),
                now.plusSeconds(2).atOffset(ZoneOffset.UTC), now.atOffset(ZoneOffset.UTC));
    }

    State findState(long roomId, Instant now) {
        return db.query("""
                SELECT concerts.available_seats
                FROM real_rooms JOIN concerts ON concerts.id = real_rooms.concert_id
                WHERE real_rooms.id = ? AND real_rooms.status <> 'CLOSED' AND real_rooms.expires_at > ?
                """, rows -> rows.next() ? new State(true, rows.getInt("available_seats")) : new State(false, 0),
                roomId, now.atOffset(ZoneOffset.UTC));
    }

    List<Long> findBotIds(int limit) {
        return db.queryForList("SELECT id FROM users WHERE role = 'BOT' ORDER BY id LIMIT ?", Long.class, limit);
    }

    List<Long> findAvailableSeats(long concertId) {
        return db.queryForList("""
                SELECT id FROM seats WHERE concert_id = ? AND status = 'AVAILABLE' ORDER BY id
                """, Long.class, concertId);
    }

    record Room(long id, long concertId, int seatCount, int botCount, long seed, Instant openAt) {
    }

    record State(boolean active, int availableSeats) {
    }
}
