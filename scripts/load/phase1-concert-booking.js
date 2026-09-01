import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const EMAIL = __ENV.EMAIL || 'user@test.com';
const PASSWORD = __ENV.PASSWORD || 'password123';
const CONCERT_ID = Number(__ENV.CONCERT_ID || 1);
const SEAT_START_ID = Number(__ENV.SEAT_START_ID || 1);
const SEAT_COUNT = Number(__ENV.SEAT_COUNT || 12);

const bookingCreated = new Counter('booking_created');
const bookingConflict = new Counter('booking_conflict');
const bookingUnexpected = new Counter('booking_unexpected');
const seatPick = new Trend('seat_pick');

http.setResponseCallback(http.expectedStatuses(200, 201, 409, 500, 503));

export const options = {
  scenarios: {
    concertWideBooking: {
      executor: 'constant-vus',
      vus: Number(__ENV.VUS || 1000),
      duration: __ENV.DURATION || '2m',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<15000'],
    booking_unexpected: ['rate<0.50'],
  },
};

export function setup() {
  const login = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email: EMAIL, password: PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } },
  );

  check(login, {
    'login is 200': (response) => response.status === 200,
    'access token exists': (response) => Boolean(response.json('data.accessToken')),
  });

  const seats = http.get(`${BASE_URL}/api/concerts/${CONCERT_ID}/seats`);
  check(seats, {
    'seats is 200': (response) => response.status === 200,
  });

  return {
    accessToken: login.json('data.accessToken'),
  };
}

export default function (data) {
  const offset = (__VU + __ITER) % SEAT_COUNT;
  const seatId = SEAT_START_ID + offset;
  seatPick.add(seatId);

  const res = http.post(
    `${BASE_URL}/api/bookings`,
    JSON.stringify({ concertId: CONCERT_ID, seatId }),
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${data.accessToken}`,
      },
      tags: {
        scenario: 'concert-wide-booking',
      },
    },
  );

  if (res.status === 201) {
    bookingCreated.add(1);
  } else if (res.status === 409) {
    bookingConflict.add(1);
  } else {
    bookingUnexpected.add(1);
  }

  check(res, {
    'booking response classified': (response) => [201, 409, 500, 503].includes(response.status),
  });

  sleep(Number(__ENV.SLEEP_SECONDS || 0.1));
}
