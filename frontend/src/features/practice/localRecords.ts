import { BEST_RECORD_KEY, isBetterRecord, type BestRecord } from './engine';

export function isBestRecord(value: unknown): value is BestRecord {
  if (typeof value !== 'object' || value === null) return false;
  const record = value as Partial<BestRecord>;
  return typeof record.round === 'number' && Number.isInteger(record.round) && record.round >= 0
    && typeof record.totalMs === 'number' && Number.isFinite(record.totalMs) && record.totalMs >= 0;
}

export function readLocalRecords(): Record<string, BestRecord> {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(BEST_RECORD_KEY) ?? '{}');
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) return {};
    return Object.fromEntries(Object.entries(parsed).filter((entry) => isBestRecord(entry[1])));
  } catch {
    // 저장소 접근이 차단돼도 익명 플레이는 계속할 수 있다.
    return {};
  }
}

export function saveLocalRecord(key: string, next: BestRecord): void {
  try {
    const records = readLocalRecords();
    if (!isBetterRecord(next, records[key])) return;
    localStorage.setItem(BEST_RECORD_KEY, JSON.stringify({ ...records, [key]: next }));
  } catch {
    // 브라우저 저장 실패는 게임 진행과 메모리의 최고 기록을 막지 않는다.
  }
}
