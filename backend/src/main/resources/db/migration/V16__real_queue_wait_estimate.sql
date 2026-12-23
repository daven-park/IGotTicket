ALTER TABLE real_room_entries
    ADD COLUMN estimated_queue_wait_seconds BIGINT,
    ADD CONSTRAINT ck_real_room_entries_estimated_queue_wait_seconds CHECK (estimated_queue_wait_seconds >= 0);
