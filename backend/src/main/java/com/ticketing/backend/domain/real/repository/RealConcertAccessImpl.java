package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.config.RealFeatureFlags;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.JdbcTemplate;

class RealConcertAccessImpl implements RealConcertAccess {

    private final JdbcTemplate db;
    private final boolean publicEnabled;

    RealConcertAccessImpl(JdbcTemplate db, Environment environment) {
        this.db = db;
        this.publicEnabled = RealFeatureFlags.publicRoundsEnabled(environment);
    }

    @Override
    public boolean existsByConcertIdAndUserId(Long concertId, Long userId) {
        return Boolean.TRUE.equals(db.queryForObject("""
                SELECT EXISTS (
                    SELECT 1 FROM real_rooms room
                    WHERE room.concert_id = ?
                      AND (room.user_id = ? OR
                           (? AND room.mode = 'PUBLIC' AND EXISTS (
                               SELECT 1 FROM real_room_entries entry
                               WHERE entry.room_id = room.id AND entry.user_id = ?
                           )))
                )
                """, Boolean.class, concertId, userId, publicEnabled, userId));
    }
}
