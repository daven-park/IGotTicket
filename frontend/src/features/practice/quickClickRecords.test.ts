import { afterEach, expect, it } from 'vitest';
import { addQuickClickRecord, readQuickClickRecords, writeQuickClickRecords } from './quickClickRecords';

const guestKey = 'igt.quickClick.v1';
const at = Date.UTC(2026, 0, 15);

afterEach(() => { localStorage.clear(); });

it('UIR-MK-25 reads stored records that predate early entries', () => {
  const best = { ms: 214, at };
  const timeout = { ms: 120001, at: at + 123001 };
  const oldHistory = { records: [best, timeout], best };
  localStorage.setItem(guestKey, JSON.stringify(oldHistory));
  expect(readQuickClickRecords(null)).toEqual(oldHistory);

  const early = { type: 'EARLY', at: at + 126000 } as const;
  const mixedHistory = { records: [best, timeout, early], best };
  localStorage.setItem(guestKey, JSON.stringify(mixedHistory));
  expect(readQuickClickRecords(null)).toEqual(mixedHistory);
});

it('UIR-MK-25 keeps a pending best upload untouched when an early round is saved', () => {
  const best = { ms: 214, at };
  const records = Array.from({ length: 20 }, (_, index) => ({ ms: best.ms + index, at: at + index }));
  const previous = { records, best, pending: best };
  const early = { type: 'EARLY', at: at + 3000 } as const;

  const updated = addQuickClickRecord(previous, early, true);
  expect(updated).toEqual({ records: [...records.slice(1), early], best, pending: best });
  expect(writeQuickClickRecords(1, updated)).toBe(true);
  expect(readQuickClickRecords(1)).toEqual(updated);
});
