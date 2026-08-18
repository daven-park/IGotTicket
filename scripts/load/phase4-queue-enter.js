import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

// This scenario deliberately uses one pre-seeded user per VU. Reusing one account
// would exercise the duplicate-session policy instead of creating a real backlog.
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const CONCERT_ID = Number(__ENV.CONCERT_ID || 1);
const RUN_ID = __ENV.RUN_ID || 'local';
const LOAD_TEST_CREDENTIAL = __ENV.LOAD_TEST_CREDENTIAL;
const EMAIL_DOMAIN = __ENV.EMAIL_DOMAIN || 'load.test';
const VUS = Number(__ENV.VUS || 100);
const MAX_WAIT_SECONDS = Number(__ENV.MAX_WAIT_SECONDS || 180);
const POLL_INTERVAL_SECONDS = Number(__ENV.POLL_INTERVAL_SECONDS || 5);
const ADMISSION_GRACE_SECONDS = Number(__ENV.ADMISSION_GRACE_SECONDS || 0);

const availabilityRateLimited = new Counter('queue_availability_rate_limited');
const queueEntered = new Counter('queue_entered');
const queueWaiting = new Counter('queue_waiting');
const queueReady = new Counter('queue_ready');
const queueTimedOut = new Counter('queue_timed_out');
const queueUnexpected = new Counter('queue_unexpected');
const loginRateLimited = new Counter('login_rate_limited');
const queueTimeToReady = new Trend('queue_time_to_ready', true);

http.setResponseCallback(http.expectedStatuses(200, 201, 204, 429));

export const options = {
  scenarios: {
    queueAdmission: {
      executor: 'per-vu-iterations',
      vus: VUS,
      iterations: 1,
      maxDuration: `${MAX_WAIT_SECONDS + 60}s`,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    queue_unexpected: ['count==0'],
  },
};

export function setup() {
  if (!LOAD_TEST_CREDENTIAL) {
    throw new Error('Set LOAD_TEST_CREDENTIAL in the execution environment before running the queue load test.');
  }

  const health = http.get(`${BASE_URL}/actuator/health`, {
    tags: { name: 'queue-health' },
  });

  if (!check(health, { 'health is 200': (response) => response.status === 200 })) {
    throw new Error('Target is not ready. Check /actuator/health before the queue run.');
  }
}

export default function () {
  const email = `queue-load-${RUN_ID}-${__VU}@${EMAIL_DOMAIN}`;
  const accessToken = login(email);
  if (!accessToken) {
    return;
  }

  const headers = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${accessToken}`,
  };

  const availability = http.get(
    `${BASE_URL}/api/concerts/${CONCERT_ID}/availability`,
    { headers, tags: { name: 'queue-availability' } },
  );
  if (availability.status === 429) {
    availabilityRateLimited.add(1);
  }
  if (!check(availability, {
    'availability is 200 or 429': (response) => [200, 429].includes(response.status),
  })) {
    queueUnexpected.add(1);
    return;
  }

  // Even early callers can receive 200 before a backlog exists. The load harness
  // enters them explicitly so every VU contributes one queue session.
  const enteredAt = Date.now();
  const enter = http.post(
    `${BASE_URL}/api/queue/enter`,
    JSON.stringify({ concertId: CONCERT_ID, clientId: `k6-${__VU}` }),
    { headers, tags: { name: 'queue-enter' } },
  );
  const session = responseData(enter);
  if (!check(enter, {
    'queue enter creates a session': (response) => response.status === 201 && Boolean(responseData(response)?.uuid),
  })) {
    queueUnexpected.add(1);
    return;
  }
  queueEntered.add(1);

  let waitingRecorded = false;
  let status = readStatus(session.uuid, headers);
  if (status?.status === 'WAITING') {
    queueWaiting.add(1);
    waitingRecorded = true;
  }

  // The API estimate is based on the configured admission rate. Sleeping first
  // avoids turning fallback polling itself into the dominant load source.
  const estimatedWait = Number(session.estimatedWaitSeconds || 0);
  const firstWait = Math.min(
    MAX_WAIT_SECONDS,
    Math.max(1, estimatedWait + ADMISSION_GRACE_SECONDS),
  );
  sleep(firstWait);

  const deadline = enteredAt + (MAX_WAIT_SECONDS * 1000);
  while (Date.now() <= deadline) {
    status = readStatus(session.uuid, headers);
    if (status?.status === 'WAITING' && !waitingRecorded) {
      queueWaiting.add(1);
      waitingRecorded = true;
    }

    if (status?.status === 'READY') {
      queueReady.add(1);
      queueTimeToReady.add(Date.now() - enteredAt);
      exitQueue(session.uuid, headers);
      return;
    }

    if (status?.status === 'EXPIRED') {
      queueUnexpected.add(1);
      return;
    }

    sleep(POLL_INTERVAL_SECONDS);
  }

  queueTimedOut.add(1);
  // Always clean up timed-out WAITING sessions so a failed run does not affect the next one.
  exitQueue(session.uuid, headers);
}

function login(email) {
  const response = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email, password: LOAD_TEST_CREDENTIAL }),
    {
      headers: { 'Content-Type': 'application/json' },
      tags: { name: 'queue-login' },
    },
  );
  const token = responseData(response)?.accessToken;
  if (response.status === 429) {
    loginRateLimited.add(1);
    return null;
  }
  if (!check(response, {
    'load user login is 200': (result) => result.status === 200 && Boolean(token),
  })) {
    queueUnexpected.add(1);
    return null;
  }
  return token;
}

function readStatus(uuid, headers) {
  const response = http.get(
    `${BASE_URL}/api/queue/status/${uuid}/snapshot`,
    { headers, tags: { name: 'queue-status-snapshot' } },
  );
  if (!check(response, {
    'queue status snapshot is 200': (result) => result.status === 200,
  })) {
    queueUnexpected.add(1);
    return null;
  }
  return responseData(response);
}

function exitQueue(uuid, headers) {
  const response = http.post(
    `${BASE_URL}/api/queue/exit`,
    JSON.stringify({ uuid }),
    { headers, tags: { name: 'queue-exit' } },
  );
  if (!check(response, {
    'queue session exits with 204': (result) => result.status === 204,
  })) {
    queueUnexpected.add(1);
  }
}

function responseData(response) {
  try {
    return response.json('data');
  } catch (_) {
    return null;
  }
}
