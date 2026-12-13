ALTER TABLE real_rooms
    ALTER COLUMN concert_id DROP NOT NULL,
    ADD COLUMN archived_sold_out BOOLEAN NOT NULL DEFAULT FALSE,
    ADD CONSTRAINT ck_real_rooms_archived_closed CHECK (concert_id IS NOT NULL OR status = 'CLOSED');

-- Personal rooms predating retention did not record a close time. A successful booking
-- gives the exact time. Otherwise expiry is the fallback for the historical row.
UPDATE real_rooms room
SET closed_at = COALESCE((
    SELECT entry.booked_at FROM real_room_entries entry
    WHERE entry.room_id = room.id AND entry.user_id = room.user_id
), room.expires_at)
WHERE room.status = 'CLOSED' AND room.closed_at IS NULL;

CREATE INDEX idx_real_rooms_retention ON real_rooms (closed_at, id)
    WHERE status = 'CLOSED' AND concert_id IS NOT NULL;

ALTER TABLE real_room_entries
    DROP CONSTRAINT real_room_entries_check,
    ADD COLUMN booked_seat_grade VARCHAR(10),
    ADD COLUMN booked_seat_section VARCHAR(10),
    ADD COLUMN booked_seat_row VARCHAR(10),
    ADD COLUMN booked_seat_number INTEGER,
    ADD CONSTRAINT ck_real_room_entries_booked_seat CHECK (
        num_nonnulls(booked_seat_grade, booked_seat_section, booked_seat_row, booked_seat_number) IN (0, 4)
        AND num_nonnulls(booked_seat_id, booked_seat_grade) = CASE WHEN booked_at IS NULL THEN 0 ELSE 1 END
    );
