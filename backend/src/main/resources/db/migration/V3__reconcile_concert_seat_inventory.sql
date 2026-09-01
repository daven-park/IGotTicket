-- V2의 수동 seed와 과거 동시 갱신에서 어긋난 concert 집계를 실제 seat 상태로 복구한다.
-- total_seats/available_seats는 파생 집계이며, seat row와 status를 source of truth로 둔다.
WITH seat_inventory AS (
    SELECT
        concert_id,
        COUNT(*)::INTEGER AS total_seats,
        COUNT(*) FILTER (WHERE status = 'AVAILABLE')::INTEGER AS available_seats
    FROM seats
    GROUP BY concert_id
)
UPDATE concerts AS concert
SET total_seats = inventory.total_seats,
    available_seats = inventory.available_seats,
    status = CASE
        WHEN concert.status = 'ENDED' THEN 'ENDED'
        WHEN inventory.available_seats = 0 THEN 'SOLD_OUT'
        ELSE 'AVAILABLE'
    END,
    updated_at = CURRENT_TIMESTAMP
FROM seat_inventory AS inventory
WHERE concert.id = inventory.concert_id;

ALTER TABLE concerts
    ADD CONSTRAINT ck_concerts_seat_inventory
    CHECK (
        total_seats >= 0
        AND available_seats >= 0
        AND available_seats <= total_seats
    );
