-- DEMO-08: retain cancelled history, enforce uniqueness only for live bookings.
-- The adopted EC2 schema has Hibernate-generated constraint names; fresh schemas use V1 names.
DO $migration$
DECLARE
    seat_attribute SMALLINT;
    existing_constraint RECORD;
BEGIN
    SELECT attnum INTO seat_attribute FROM pg_attribute
    WHERE attrelid = 'public.bookings'::regclass AND attname = 'seat_id' AND NOT attisdropped;
    IF seat_attribute IS NULL THEN
        RAISE EXCEPTION 'booking_seat_column_missing';
    END IF;
    FOR existing_constraint IN
        SELECT conname FROM pg_constraint
        WHERE conrelid = 'public.bookings'::regclass AND contype = 'u'
          AND conkey = ARRAY[seat_attribute]::SMALLINT[]
    LOOP
        EXECUTE format('ALTER TABLE public.bookings DROP CONSTRAINT %I', existing_constraint.conname);
    END LOOP;
END;
$migration$;

CREATE UNIQUE INDEX uk_bookings_confirmed_seat
    ON public.bookings(seat_id) WHERE status = 'CONFIRMED';
