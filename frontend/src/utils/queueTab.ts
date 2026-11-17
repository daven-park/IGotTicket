const CLIENT_ID_KEY = 'ticketvault-queue-client-id';

export interface QueueTabSession {
  uuid: string;
  ownerClientId: string;
}

function queueSessionKey(concertId: number) {
  return `ticketvault-queue-session:${concertId}`;
}

export function getQueueClientId(): string {
  const existing = sessionStorage.getItem(CLIENT_ID_KEY);
  if (existing) return existing;

  const clientId = crypto.randomUUID();
  sessionStorage.setItem(CLIENT_ID_KEY, clientId);
  return clientId;
}

export function saveQueueTabSession(concertId: number, session: QueueTabSession) {
  localStorage.setItem(queueSessionKey(concertId), JSON.stringify(session));
}

export function clearQueueTabSession(concertId: number) {
  localStorage.removeItem(queueSessionKey(concertId));
}

export function readQueueTabSession(concertId: number): QueueTabSession | null {
  const raw = localStorage.getItem(queueSessionKey(concertId));
  if (!raw) return null;

  try {
    return JSON.parse(raw) as QueueTabSession;
  } catch {
    clearQueueTabSession(concertId);
    return null;
  }
}

export function queueTabStorageKey(concertId: number) {
  return queueSessionKey(concertId);
}
