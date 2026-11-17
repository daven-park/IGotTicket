BEGIN;
SELECT pg_advisory_xact_lock(771724920117);
DO $seed$
DECLARE
    demo_title TEXT;
    demo_concert_id BIGINT;
    existing_count INTEGER;
BEGIN
    FOREACH demo_title IN ARRAY ARRAY['Virtual Room Demo: Stage A', 'Virtual Room Demo: Stage B'] LOOP
        SELECT count(*) INTO existing_count FROM concerts WHERE title = demo_title;
        IF existing_count > 1 THEN
            RAISE EXCEPTION 'demo_title_ambiguous';
        END IF;
        IF existing_count = 0 THEN
            INSERT INTO concerts (title,artist,venue,concert_date,total_seats,available_seats,price,status,created_at,updated_at)
            VALUES (demo_title,'Virtual Room Demo Ensemble','Virtual Room Demo Hall',
                    CURRENT_TIMESTAMP + INTERVAL '30 days',16,16,30000,'AVAILABLE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            RETURNING id INTO demo_concert_id;
            INSERT INTO seats (concert_id,section,seat_row,seat_number,grade,price,status,created_at,updated_at)
            SELECT demo_concert_id, CASE WHEN s <= 8 THEN 'A' ELSE 'B' END,
                   (((s-1)%8)/4+1)::TEXT, (s-1)%4+1,
                   CASE WHEN s <= 8 THEN 'VIP' ELSE 'R' END,
                   CASE WHEN s <= 8 THEN 50000 ELSE 30000 END,
                   'AVAILABLE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP FROM generate_series(1,16) AS s;
        ELSE
            IF NOT EXISTS (SELECT 1 FROM concerts WHERE title = demo_title
                           AND artist = 'Virtual Room Demo Ensemble' AND venue = 'Virtual Room Demo Hall') THEN
                RAISE EXCEPTION 'demo_marker_conflict';
            END IF;
            SELECT id INTO demo_concert_id FROM concerts WHERE title = demo_title;
        END IF;
        IF (SELECT count(*) FROM seats s WHERE s.concert_id = demo_concert_id) <> 16
           OR EXISTS (SELECT 1 FROM concerts c WHERE c.id = demo_concert_id AND
             (c.total_seats <> 16 OR c.available_seats <>
              (SELECT count(*) FROM seats s WHERE s.concert_id = demo_concert_id AND s.status = 'AVAILABLE'))) THEN
            RAISE EXCEPTION 'demo_inventory_mismatch';
        END IF;
    END LOOP;
END;
$seed$;
SELECT json_build_object('operation','seed','apply',true,
 'demo_concerts',(SELECT count(*) FROM concerts WHERE title IN ('Virtual Room Demo: Stage A','Virtual Room Demo: Stage B')
                   AND artist='Virtual Room Demo Ensemble' AND venue='Virtual Room Demo Hall'),
 'demo_seats',(SELECT count(*) FROM seats s JOIN concerts c ON c.id=s.concert_id
              WHERE c.title IN ('Virtual Room Demo: Stage A','Virtual Room Demo: Stage B')
                AND c.artist='Virtual Room Demo Ensemble' AND c.venue='Virtual Room Demo Hall'),
 'inventory_matches',NOT EXISTS (
   SELECT 1 FROM concerts c WHERE c.title IN ('Virtual Room Demo: Stage A','Virtual Room Demo: Stage B') AND
     (c.total_seats <> (SELECT count(*) FROM seats s WHERE s.concert_id=c.id)
      OR c.available_seats <> (SELECT count(*) FROM seats s WHERE s.concert_id=c.id AND s.status='AVAILABLE'))));
COMMIT;
