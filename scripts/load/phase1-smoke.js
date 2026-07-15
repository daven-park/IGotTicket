import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';

export const options = {
  scenarios: {
    smoke: {
      executor: 'constant-vus',
      vus: Number(__ENV.VUS || 5),
      duration: __ENV.DURATION || '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.05'],
    http_req_duration: ['p(95)<2000'],
  },
};

export default function () {
  const health = http.get(`${BASE_URL}/actuator/health`);
  check(health, {
    'health is 200': (res) => res.status === 200,
    'health is UP': (res) => res.json('status') === 'UP',
  });

  const concerts = http.get(`${BASE_URL}/api/concerts?page=0&size=10`);
  check(concerts, {
    'concerts is 200': (res) => res.status === 200,
    'concerts success': (res) => res.json('success') === true,
  });

  const seats = http.get(`${BASE_URL}/api/concerts/1/seats`);
  check(seats, {
    'seats is 200': (res) => res.status === 200,
    'seats success': (res) => res.json('success') === true,
  });

  sleep(1);
}
