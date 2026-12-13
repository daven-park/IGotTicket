const STORAGE_KEY = 'igt.quickClick.v1';
const MAX_RECORDS = 20;

export interface QuickClickRecord {
  ms: number;
  at: number;
}

export interface QuickClickRecords {
  records: QuickClickRecord[];
  best: QuickClickRecord | null;
  pending?: QuickClickRecord;
}

function storageKey(ownerId: number | null): string {
  return ownerId === null ? STORAGE_KEY : `${STORAGE_KEY}:user:${ownerId}`;
}

function isRecord(value: unknown): value is QuickClickRecord {
  const record = value as Partial<QuickClickRecord> | null;
  return Number.isFinite(record?.ms) && Number.isFinite(record?.at);
}

export function readQuickClickRecords(ownerId: number | null): QuickClickRecords {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey(ownerId)) ?? '{}');
    return {
      records: Array.isArray(stored.records) ? stored.records.filter(isRecord).slice(-MAX_RECORDS) : [],
      best: isRecord(stored.best) ? stored.best : null,
      pending: isRecord(stored.pending) ? stored.pending : undefined,
    };
  } catch {
    return { records: [], best: null };
  }
}

export function addQuickClickRecord(
  history: QuickClickRecords, record: QuickClickRecord, canUpload: boolean,
): QuickClickRecords {
  const isBest = history.best === null || record.ms < history.best.ms;
  return {
    records: [...history.records, record].slice(-MAX_RECORDS),
    best: isBest ? record : history.best,
    pending: canUpload && isBest ? record : history.pending,
  };
}

export function writeQuickClickRecords(ownerId: number | null, history: QuickClickRecords): boolean {
  try {
    localStorage.setItem(storageKey(ownerId), JSON.stringify(history));
    return true;
  } catch {
    return false;
  }
}
