import { beforeEach, describe, expect, test } from 'vitest';
import { clearQueueTabSession, getQueueClientId, queueTabStorageKey, readQueueTabSession, saveQueueTabSession } from './queueTab';

beforeEach(() => { localStorage.clear(); sessionStorage.clear(); });

describe('FE-QUEUE-01 tab session contract', () => {
  test('creates a client identity and reuses it in the same tab', () => {
    const id = getQueueClientId();
    expect(id).toMatch(/^[0-9a-f-]{36}$/);
    expect(getQueueClientId()).toBe(id);
    sessionStorage.clear();
    expect(getQueueClientId()).not.toBe(id);
  });
  test('keeps concert sessions isolated', () => {
    const session = { uuid: crypto.randomUUID(), ownerClientId: getQueueClientId() };
    saveQueueTabSession(101, session);
    expect(readQueueTabSession(101)).toEqual(session);
    expect(readQueueTabSession(102)).toBeNull();
    expect(queueTabStorageKey(101)).not.toBe(queueTabStorageKey(102));
    saveQueueTabSession(102, session);
    clearQueueTabSession(101);
    expect(readQueueTabSession(101)).toBeNull();
    expect(readQueueTabSession(102)).toEqual(session);
  });
  test('removes malformed JSON and returns null', () => {
    localStorage.setItem(queueTabStorageKey(101), '{');
    expect(readQueueTabSession(101)).toBeNull();
    expect(localStorage.getItem(queueTabStorageKey(101))).toBeNull();
  });
});
