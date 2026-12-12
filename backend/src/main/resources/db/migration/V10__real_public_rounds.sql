DROP INDEX uk_real_rooms_active_user;

ALTER TABLE real_rooms
    ALTER COLUMN user_id DROP NOT NULL,
    DROP CONSTRAINT real_rooms_seat_count_check,
    DROP CONSTRAINT real_rooms_bot_count_check,
    DROP CONSTRAINT real_rooms_wait_minutes_check,
    ADD COLUMN mode VARCHAR(20) NOT NULL DEFAULT 'PERSONAL' CHECK (mode IN ('PERSONAL', 'PUBLIC')),
    ADD COLUMN slot_start TIMESTAMP(6) WITH TIME ZONE,
    ADD COLUMN real_count INTEGER,
    ADD COLUMN closed_at TIMESTAMP(6) WITH TIME ZONE,
    ADD CONSTRAINT ck_real_rooms_mode_options CHECK (
        (mode = 'PERSONAL' AND user_id IS NOT NULL AND slot_start IS NULL AND real_count IS NULL
            AND seat_count IN (300, 500, 1000, 3000, 5000, 10000)
            AND bot_count IN (1000, 3000) AND wait_minutes IN (1, 3, 5))
        OR
        (mode = 'PUBLIC' AND user_id IS NULL AND slot_start IS NOT NULL
            AND seat_count = 500 AND wait_minutes > 0 AND bot_count BETWEEN 0 AND 10000
            AND (real_count IS NULL OR real_count >= 0)
            AND (status <> 'WAITING' OR real_count IS NULL)
            AND (status <> 'OPEN' OR real_count IS NOT NULL)
            AND bot_count = CASE WHEN real_count IS NULL THEN 0 ELSE greatest(0, 10000 - real_count) END)
    );

CREATE UNIQUE INDEX uk_real_rooms_active_user ON real_rooms (user_id)
    WHERE mode = 'PERSONAL' AND status <> 'CLOSED';
CREATE UNIQUE INDEX uk_real_rooms_public_slot ON real_rooms (slot_start) WHERE mode = 'PUBLIC';

ALTER TABLE real_room_entries
    ALTER COLUMN click_ms DROP NOT NULL,
    ALTER COLUMN queue_position DROP NOT NULL,
    ALTER COLUMN queue_total DROP NOT NULL,
    ADD COLUMN sold_out_at TIMESTAMP(6) WITH TIME ZONE,
    ADD CONSTRAINT ck_real_room_entries_queue_record CHECK (
        (click_ms IS NULL) = (queue_position IS NULL)
        AND (click_ms IS NULL) = (queue_total IS NULL)
        AND (booked_at IS NULL OR click_ms IS NOT NULL)
        AND (sold_out_at IS NULL OR (booked_at IS NULL AND click_ms IS NOT NULL))
    );
