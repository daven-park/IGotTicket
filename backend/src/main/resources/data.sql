-- 테스트 계정
-- password: password123
INSERT INTO users (id, email, password, name, role, created_at, updated_at)
VALUES
    (1, 'user@test.com', '$2y$10$uUakgqds7vLkKR0gAJ9m1u/zGeTGmO3VTBdClDvTZGvZaGNFgmRyC', '테스트유저', 'USER', now(), now()),
    (2, 'admin@test.com', '$2y$10$uUakgqds7vLkKR0gAJ9m1u/zGeTGmO3VTBdClDvTZGvZaGNFgmRyC', '테스트관리자', 'ADMIN', now(), now());

-- 테스트 콘서트
INSERT INTO concerts (
    id, title, artist, venue, concert_date,
    total_seats, available_seats, price, image_url, status, created_at, updated_at
)
VALUES
    (1, '아이유 콘서트 - 봄의 멜로디', '아이유', '올림픽 체조경기장', '2026-06-20 18:00:00',
     12, 12, 150000, 'https://example.com/posters/iu-spring.jpg', 'AVAILABLE', now(), now()),
    (2, 'DAY6 월드투어 서울 앵콜', 'DAY6', 'KSPO DOME', '2026-07-05 19:00:00',
     12, 12, 130000, 'https://example.com/posters/day6-seoul.jpg', 'AVAILABLE', now(), now());

-- 테스트 좌석
INSERT INTO seats (
    id, concert_id, section, seat_row, seat_number, grade, price, status, created_at, updated_at
)
VALUES
    (1, 1, 'A', '1', 1, 'VIP', 150000, 'AVAILABLE', now(), now()),
    (2, 1, 'A', '1', 2, 'VIP', 150000, 'AVAILABLE', now(), now()),
    (3, 1, 'A', '2', 1, 'R', 130000, 'AVAILABLE', now(), now()),
    (4, 1, 'A', '2', 2, 'R', 130000, 'AVAILABLE', now(), now()),
    (5, 1, 'B', '1', 1, 'S', 110000, 'AVAILABLE', now(), now()),
    (6, 1, 'B', '1', 2, 'S', 110000, 'AVAILABLE', now(), now()),
    (7, 2, 'A', '1', 1, 'VIP', 130000, 'AVAILABLE', now(), now()),
    (8, 2, 'A', '1', 2, 'VIP', 130000, 'AVAILABLE', now(), now()),
    (9, 2, 'A', '2', 1, 'R', 110000, 'AVAILABLE', now(), now()),
    (10, 2, 'A', '2', 2, 'R', 110000, 'AVAILABLE', now(), now()),
    (11, 2, 'B', '1', 1, 'S', 90000, 'AVAILABLE', now(), now()),
    (12, 2, 'B', '1', 2, 'S', 90000, 'AVAILABLE', now(), now());

SELECT setval('users_id_seq', (SELECT MAX(id) FROM users));
SELECT setval('concerts_id_seq', (SELECT MAX(id) FROM concerts));
SELECT setval('seats_id_seq', (SELECT MAX(id) FROM seats));
