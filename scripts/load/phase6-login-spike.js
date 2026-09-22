import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

// This is a controlled overload experiment for the authentication bulkhead.
// It intentionally starts every login together, but it never creates a queue
// session or modifies a reservation/seat.
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const RUN_ID = __ENV.RUN_ID || 'local';
const LOAD_TEST_CREDENTIAL = __ENV.LOAD_TEST_CREDENTIAL;
const EMAIL_DOMAIN = __ENV.EMAIL_DOMAIN || 'load.test';
const VUS = Number(__ENV.VUS || 20);

const loginSucceeded = new Counter('login_spike_succeeded');
const loginRateLimited = new Counter('login_spike_rate_limited');
const loginUnexpected = new Counter('login_spike_unexpected');

http.setResponseCallback(http.expectedStatuses(200, 429));

export const options = {
  scenarios: {
    loginSpike: {
      executor: 'per-vu-iterations',
      vus: VUS,
      iterations: 1,
      maxDuration: '60s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    login_spike_unexpected: ['count==0'],
    login_spike_rate_limited: ['count>0'],
    login_spike_succeeded: ['count>0'],
  },
};

export function setup() {
  if (!LOAD_TEST_CREDENTIAL) {
    throw new Error('Set LOAD_TEST_CREDENTIAL before running the login spike.');
  }

  const health = http.get(`${BASE_URL}/actuator/health`, { tags: { name: 'login-spike-health' } });
  if (!check(health, {
    'health is 200': (response) => response.status === 200,
    'health is UP': (response) => response.json('status') === 'UP',
  })) {
    throw new Error('Target is not ready. Check /actuator/health before the login spike.');
  }
}

export default function () {
  const email = `queue-load-${RUN_ID}-${__VU}@${EMAIL_DOMAIN}`;
  const response = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email, password: LOAD_TEST_CREDENTIAL }),
    {
      headers: { 'Content-Type': 'application/json' },
      tags: { name: 'login-spike-login' },
    },
  );

  if (response.status === 200 && response.json('data.accessToken')) {
    loginSucceeded.add(1);
    return;
  }
  if (response.status === 429) {
    loginRateLimited.add(1);
    return;
  }

  loginUnexpected.add(1);
  check(response, { 'login is an expected 200 or 429': () => false });
}
