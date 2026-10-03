import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

// This scenario isolates QueueService, Redis, and the admission scheduler.
// setup() authenticates one pre-seeded account per VU sequentially; the VU phase
// then runs only queue enter -> status snapshot -> READY -> exit.
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const CONCERT_ID = Number(__ENV.CONCERT_ID || 1);
const RUN_ID = __ENV.RUN_ID || 'local';
const LOAD_TEST_CREDENTIAL = __ENV.LOAD_TEST_CREDENTIAL;
const TOKEN_FILE = __ENV.TOKEN_FILE;
const EMAIL_DOMAIN = __ENV.EMAIL_DOMAIN || 'load.test';
const VUS = Number(__ENV.VUS || 100);
const MAX_WAIT_SECONDS = Number(__ENV.MAX_WAIT_SECONDS || 180);
const POLL_INTERVAL_SECONDS = Number(__ENV.POLL_INTERVAL_SECONDS || 5);
const ADMISSION_GRACE_SECONDS = Number(__ENV.ADMISSION_GRACE_SECONDS || 1);
const ENTER_RETRY_DELAYS_SECONDS = [0.2, 0.5];
const VERIFY_EXIT = __ENV.VERIFY_EXIT === 'true';
const API_P95_MS = Number(__ENV.QUEUE_API_P95_MS || 0);

// At a larger VU count, sequential BCrypt logins in setup() can dominate the
// run or stall before any queue request is sent. A token CSV prepared by
// prepare-phase4-queue-tokens.sh keeps authentication outside this scenario.
const preparedTokens = TOKEN_FILE ? readPreparedTokens(TOKEN_FILE) : null;

const queueEntered = new Counter('queue_entered');
const queueWaiting = new Counter('queue_waiting');
const queueReady = new Counter('queue_ready');
const queueExited = new Counter('queue_exited');
const queueTimedOut = new Counter('queue_timed_out');
const queueUnexpected = new Counter('queue_unexpected');
const queueEnterRetries = new Counter('queue_enter_retries');
const queueTimeToReady = new Trend('queue_time_to_ready', true);
const queueApiDuration = new Trend('queue_api_duration', true);
const queueHttp429 = new Counter('queue_http_429');
const queueHttp5xx = new Counter('queue_http_5xx');
const queueExitVerified = new Counter('queue_exit_verified');

http.setResponseCallback(http.expectedStatuses(200, 201, 204));

export const options = {
  // Sequential token acquisition can take longer than k6's default setup timeout
  // because every account performs a BCrypt password verification.
  setupTimeout: '10m',
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'],
  scenarios: {
    queueAdmissionOnly: {
      executor: 'per-vu-iterations',
      vus: VUS,
      iterations: 1,
      maxDuration: `${MAX_WAIT_SECONDS + 60}s`,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    queue_unexpected: ['count==0'],
    queue_timed_out: ['count==0'],
    queue_ready: [`count==${VUS}`],
    queue_exited: [`count==${VUS}`],
    ...(VERIFY_EXIT ? { queue_exit_verified: [`count==${VUS}`] } : {}),
    ...(API_P95_MS > 0 ? { queue_api_duration: [`p(95)<${API_P95_MS}`] } : {}),
  },
};

export function setup() {
  if (!preparedTokens && !LOAD_TEST_CREDENTIAL) {
    throw new Error('Set LOAD_TEST_CREDENTIAL in the execution environment before running the queue load test.');
  }

  const health = http.get(`${BASE_URL}/actuator/health`, {
    tags: { name: 'queue-health' },
  });
  if (!check(health, { 'health is 200': (response) => response.status === 200 })) {
    throw new Error('Target is not ready. Check /actuator/health before the queue run.');
  }

  if (preparedTokens) {
    if (preparedTokens.length < VUS) {
      throw new Error(`TOKEN_FILE contains ${preparedTokens.length} tokens, but VUS=${VUS}.`);
    }
    return { tokens: preparedTokens.slice(0, VUS) };
  }

  const tokens = [];
  for (let index = 1; index <= VUS; index += 1) {
    const email = `queue-load-${RUN_ID}-${index}@${EMAIL_DOMAIN}`;
    tokens.push(loginForSetup(email));
  }
  return { tokens };
}

function readPreparedTokens(tokenFile) {
  const rows = open(tokenFile).trim().split(/\r?\n/);
  const header = rows.shift();
  if (header !== 'accessToken') {
    throw new Error('TOKEN_FILE must start with the accessToken CSV header.');
  }
  return rows.filter((token) => token.length > 0);
}

export default function (data) {
  const accessToken = data.tokens[__VU - 1];
  if (!accessToken) {
    throw new Error(`No access token prepared for VU ${__VU}.`);
  }

  const headers = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${accessToken}`,
  };

  let uuid;
  try {
    const enteredAt = Date.now();
    const session = enterQueueWithRetry(headers);
    if (!check(session, {
      'queue enter creates a session': () => Boolean(session?.uuid),
    })) {
      queueUnexpected.add(1);
      return;
    }

    uuid = session.uuid;
    queueEntered.add(1);

    let waitingRecorded = false;
    let status = readStatus(uuid, headers);
    if (!status) {
      return;
    }
    if (status.status === 'WAITING') {
      queueWaiting.add(1);
      waitingRecorded = true;
    }

    // The estimate follows the configured admission rate. Waiting first prevents
    // fallback polling from becoming the dominant workload at 500 VUs.
    const estimatedWait = Number(session.estimatedWaitSeconds || 0);
    const firstWait = Math.min(
      MAX_WAIT_SECONDS,
      Math.max(1, estimatedWait + ADMISSION_GRACE_SECONDS),
    );
    sleep(firstWait);

    const deadline = enteredAt + (MAX_WAIT_SECONDS * 1000);
    while (Date.now() <= deadline) {
      status = readStatus(uuid, headers);
      if (!status) {
        return;
      }
      if (status.status === 'WAITING' && !waitingRecorded) {
        queueWaiting.add(1);
        waitingRecorded = true;
      }
      if (status.status === 'READY') {
        queueReady.add(1);
        queueTimeToReady.add(Date.now() - enteredAt);
        return;
      }
      if (status.status === 'EXPIRED') {
        queueUnexpected.add(1);
        return;
      }

      sleep(POLL_INTERVAL_SECONDS);
    }

    queueTimedOut.add(1);
  } finally {
    // A completed, expired, or failed lifecycle must not leave an active/waiting
    // session behind and influence the following load-test run.
    if (uuid) {
      exitQueue(uuid, headers);
    }
  }
}

function enterQueueWithRetry(headers) {
  const payload = JSON.stringify({ concertId: CONCERT_ID, clientId: `queue-only-${__VU}` });
  for (let attempt = 0; attempt <= ENTER_RETRY_DELAYS_SECONDS.length; attempt += 1) {
    const response = http.post(
      `${BASE_URL}/api/queue/enter`,
      payload,
      {
        headers,
        tags: { name: 'queue-enter' },
        // A deployed backend returns 503 for a transient Redis timeout. It is
        // measured separately by queue_enter_retries and retried with the same
        // clientId, so it must not make the terminal lifecycle look failed.
        responseCallback: http.expectedStatuses(200, 201, 503),
      },
    );
    recordQueueResponse(response);
    const session = responseData(response);
    if ([200, 201].includes(response.status) && session?.uuid) {
      return session;
    }
    if (response.status !== 503 || attempt === ENTER_RETRY_DELAYS_SECONDS.length) {
      return null;
    }
    queueEnterRetries.add(1);
    sleep(ENTER_RETRY_DELAYS_SECONDS[attempt]);
  }
  return null;
}

function loginForSetup(email) {
  const response = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email, password: LOAD_TEST_CREDENTIAL }),
    {
      headers: { 'Content-Type': 'application/json' },
      tags: { name: 'queue-token-setup-login' },
    },
  );
  const token = responseData(response)?.accessToken;
  if (!check(response, {
    'setup login is 200': (result) => result.status === 200 && Boolean(token),
  })) {
    throw new Error(`Could not prepare an access token for ${email}.`);
  }
  return token;
}

function readStatus(uuid, headers) {
  const response = http.get(
    `${BASE_URL}/api/queue/status/${uuid}/snapshot`,
    { headers, tags: { name: 'queue-status-snapshot' } },
  );
  recordQueueResponse(response);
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
  recordQueueResponse(response);
  if (!check(response, {
    'queue session exits with 204': (result) => result.status === 204,
  })) {
    queueUnexpected.add(1);
    return;
  }
  queueExited.add(1);
  if (VERIFY_EXIT) {
    const verification = http.get(`${BASE_URL}/api/queue/status/${uuid}/snapshot`, {
      headers,
      tags: { name: 'queue-exit-verification' },
      responseCallback: http.expectedStatuses(404),
    });
    // Keep post-exit verification latency out of the lifecycle API trend.
    queueHttp429.add(verification.status === 429 ? 1 : 0);
    queueHttp5xx.add(verification.status >= 500 ? 1 : 0);
    if (check(verification, { 'exited session is absent': (result) => result.status === 404 })) {
      queueExitVerified.add(1);
    } else {
      queueUnexpected.add(1);
    }
  }
}

function recordQueueResponse(response) {
  queueApiDuration.add(response.timings.duration);
  queueHttp429.add(response.status === 429 ? 1 : 0);
  queueHttp5xx.add(response.status >= 500 ? 1 : 0);
}

function responseData(response) {
  try {
    return response.json('data');
  } catch (_) {
    return null;
  }
}
