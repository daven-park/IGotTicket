TRUNCATE TABLE external_concerts RESTART IDENTITY;

INSERT INTO external_concerts
    (source, external_id, title, venue, start_date, end_date, poster_url, detail_url,
     last_seen_at, created_at, updated_at)
VALUES
    ('YES24', 'later', 'Synthetic late show', NULL, DATE '2027-02-01', DATE '2027-02-01',
     NULL, 'https://example.test/later', '2026-12-01 12:30:45', '2026-12-01', '2026-12-01'),
    ('MELON_TICKET', 'first', 'Synthetic first show', 'Test hall', DATE '2027-01-01', DATE '2027-01-02',
     'https://example.test/poster.jpg', 'https://example.test/first',
     '2026-12-01 12:30:45', '2026-12-01', '2026-12-01'),
    ('YES24', 'second', 'Synthetic second show', NULL, DATE '2027-01-01', DATE '2027-01-01',
     NULL, 'https://example.test/second', '2026-12-01 12:30:45', '2026-12-01', '2026-12-01');
