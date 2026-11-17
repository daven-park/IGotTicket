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

// setup()의 로그인 성공(200)도 http_req_failed에서 정상으로 집계한다.
http.setResponseCallback(http.expectedStatuses(200, 201, 409, 500, 503));

export const options = {
  scenarios: {
    singleSeatRace: {
      executor: 'constant-vus',
      vus: Number(__ENV.VUS || 500),
      duration: __ENV.DURATION || '1m',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<10000'],
    booking_created: ['count<=1'],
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
        scenario: 'single-seat-race',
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
    'booking created/conflict/server-pressure': (response) => [201, 409, 500, 503].includes(response.status),
  });

  sleep(Number(__ENV.SLEEP_SECONDS || 0.1));
}
