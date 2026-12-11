const STORAGE_KEY = 'igt.quickClick.v1';
const MAX_RECORDS = 20;

interface QuickClickRecord {
  ms: number;
  at: number;
}

interface QuickClickRecords {
  records: QuickClickRecord[];
  best: QuickClickRecord | null;
}

function isRecord(value: unknown): value is QuickClickRecord {
  const record = value as Partial<QuickClickRecord> | null;
  return Number.isFinite(record?.ms) && Number.isFinite(record?.at);
}

export function readQuickClickRecords(): QuickClickRecords {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}');
    return {
      records: Array.isArray(stored.records) ? stored.records.filter(isRecord).slice(-MAX_RECORDS) : [],
      best: isRecord(stored.best) ? stored.best : null,
    };
  } catch {
    return { records: [], best: null };
  }
}

export function saveQuickClickRecord(history: QuickClickRecords, record: QuickClickRecord): QuickClickRecords {
  const next = {
    records: [...history.records, record].slice(-MAX_RECORDS),
    best: history.best && history.best.ms <= record.ms ? history.best : record,
  };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Keep the record available for this session when browser storage is blocked.
  }
  return next;
}
