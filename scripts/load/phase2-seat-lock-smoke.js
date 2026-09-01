import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const EMAIL = __ENV.EMAIL || 'user@test.com';
const PASSWORD = __ENV.PASSWORD || 'password123';
const CONCERT_ID = Number(__ENV.CONCERT_ID || 1);
const SEAT_ID = Number(__ENV.SEAT_ID || 1);

const bookingCreated = new Counter('booking_created');
const bookingConflict = new Counter('booking_conflict');
const bookingUnexpected = new Counter('booking_unexpected');

http.setResponseCallback(http.expectedStatuses(200, 201, 409));

export const options = {
  scenarios: {
    phase2SeatLockSmoke: {
      executor: 'constant-vus',
      vus: Number(__ENV.VUS || 10),
      duration: __ENV.DURATION || '10s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<3000'],
    booking_created: ['count<=1'],
    booking_unexpected: ['count==0'],
  },
};

export function setup() {
  const res = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email: EMAIL, password: PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } },
  );

  check(res, {
    'login is 200': (response) => response.status === 200,
    'access token exists': (response) => Boolean(response.json('data.accessToken')),
  });

  return {
    accessToken: res.json('data.accessToken'),
  };
}

export default function (data) {
  const res = http.post(
    `${BASE_URL}/api/bookings`,
    JSON.stringify({ concertId: CONCERT_ID, seatId: SEAT_ID }),
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${data.accessToken}`,
      },
      tags: {
        scenario: 'phase2-seat-lock-smoke',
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
    'booking created or conflict only': (response) => response.status === 201 || response.status === 409,
  });

  sleep(Number(__ENV.SLEEP_SECONDS || 0.1));
}
