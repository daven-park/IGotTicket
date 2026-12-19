import type { PracticeResultRequest, PracticeScope } from '../../api/practice';
import { SITE_PRESETS, VENUES, isBetterRecord, type BestRecord } from './engine';
import { isBestRecord, readLocalRecords } from './localRecords';

const CONTINUATION_KEY = 'ticketvault-practice-continuation';
const CONTINUATION_TTL_MS = 15 * 60 * 1_000;
const MAX_REACHED_ROUND = 10_000;
const MAX_TOTAL_MS = 86_400_000;
export type PracticeContinuation = {
  scope: PracticeScope;
  issuedAt: number;
} & ({ kind: 'start'; competition?: boolean } | { kind: 'upload'; record: BestRecord });

export function scopeKey(scope: PracticeScope): string {
  return `${scope.mode}:${scope.siteId}:${scope.venueId ?? 'all'}`;
}

export function uploadKey(request: PracticeResultRequest): string {
  return `${scopeKey(request)}:${request.reachedRound}:${request.totalMs}`;
}

export function bestForUpload(scope: PracticeScope, memoryBest?: BestRecord): BestRecord | undefined {
  const localKey = scope.mode === 'challenge' ? `challenge:${scope.siteId}` : `${scope.siteId}:${scope.venueId}`;
  const local = readLocalRecords()[localKey];
  if (local && isBetterRecord(local, memoryBest)) return local;
  return memoryBest ?? local;
}

export function resultRequest(scope: PracticeScope, record: BestRecord | undefined): PracticeResultRequest | null {
  if (!record || !isBestRecord(record) || record.round < 1 || record.round > MAX_REACHED_ROUND || record.totalMs > MAX_TOTAL_MS) return null;
  // performance.now()의 소수 밀리초를 서버의 양수 정수 계약으로 변환한다.
  return { ...scope, reachedRound: record.round, totalMs: Math.max(1, Math.round(record.totalMs)) };
}

function isScope(value: unknown): value is PracticeScope {
  if (typeof value !== 'object' || value === null) return false;
  const scope = value as Partial<PracticeScope>;
  if (scope.mode !== 'practice' && scope.mode !== 'challenge') return false;
  if (!SITE_PRESETS.some((preset) => preset.id === scope.siteId)) return false;
  return scope.mode === 'challenge' ? scope.venueId === null : VENUES.some((venue) => venue.id === scope.venueId);
}

export function readContinuation(): PracticeContinuation | undefined {
  try {
    const parsed: unknown = JSON.parse(sessionStorage.getItem(CONTINUATION_KEY) ?? 'null');
    if (typeof parsed !== 'object' || parsed === null) return undefined;
    const value = parsed as Record<string, unknown>;
    if (!isScope(value.scope) || typeof value.issuedAt !== 'number' || !Number.isFinite(value.issuedAt)) return undefined;
    const age = Date.now() - value.issuedAt;
    if (age < 0 || age > CONTINUATION_TTL_MS) return undefined;
    if (value.kind === 'start') {
      const competition = value.scope.mode === 'practice' && value.competition === true;
      return { kind: 'start', scope: value.scope, issuedAt: value.issuedAt, ...(competition && { competition }) };
    }
    if (value.kind === 'upload' && isBestRecord(value.record) && resultRequest(value.scope, value.record)) {
      return { kind: 'upload', scope: value.scope, record: value.record, issuedAt: value.issuedAt };
    }
  } catch {
    // 저장소 차단·손상은 익명 플레이를 중단하지 않는다.
  }
  return undefined;
}

export function saveContinuation(action: PracticeContinuation): boolean {
  try {
    sessionStorage.setItem(CONTINUATION_KEY, JSON.stringify(action));
    return true;
  } catch {
    return false;
  }
}

export function clearContinuation(): boolean {
  try {
    sessionStorage.removeItem(CONTINUATION_KEY);
    return true;
  } catch {
    return false;
  }
}
