const KEY = 'igt.quickClick.noticeHidden.v1';

function today(): string {
  return new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);
}

function read(): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}') ?? {};
  } catch {
    return {};
  }
}

export function noticeHiddenToday(site: string): boolean {
  return read()[site] === today();
}

export function hideNoticeToday(site: string): void {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...read(), [site]: today() }));
  } catch {
    // 저장할 수 없으면 이번에만 닫는다.
  }
}
