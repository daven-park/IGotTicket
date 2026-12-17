import { useEffect, useState } from 'react';
import { getExternalConcerts, type ExternalConcertPage } from '../api/externalConcert';
import { ExternalConcert, ExternalConcertSource } from '../types/externalConcert';

const PAGE_SIZE = 20;
const controlClass = 'min-h-11 border px-4 py-2 text-[15px]';
const neutralControlClass = 'border-[#c7c7cc] dark:border-[#595964]';
const mutedClass = 'text-[#555555] dark:text-[#c7c7cc]';
const solidButtonClass = 'min-h-11 bg-[#0a0a0a] px-5 py-2 text-sm font-bold text-white hover:bg-[#3a3a3c] dark:bg-white dark:text-[#0a0a0a]';

const SOURCE_LABELS: Record<ExternalConcertSource, string> = {
  MELON_TICKET: '멜론티켓',
  YES24: 'YES24',
  NOL_TICKET: 'NOL티켓',
  INTERPARK: '인터파크',
};

const SOURCE_TABS: { source?: ExternalConcertSource; label: string }[] = [
  { label: '전체' },
  { source: 'MELON_TICKET', label: SOURCE_LABELS.MELON_TICKET },
  { source: 'YES24', label: SOURCE_LABELS.YES24 },
  { source: 'NOL_TICKET', label: SOURCE_LABELS.NOL_TICKET },
  { source: 'INTERPARK', label: SOURCE_LABELS.INTERPARK },
];

type LoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'done'; result: ExternalConcertPage };

/** "2026-12-25" → "2026.12.25"; a one-day run shows a single date (AGG-15). */
function formatPeriod(startDate: string, endDate: string) {
  const dotted = (date: string) => date.split('-').join('.');
  return startDate === endDate ? dotted(startDate) : `${dotted(startDate)} ~ ${dotted(endDate)}`;
}

/** Only valid absolute HTTP(S) addresses from the catalog can be used. */
function safeExternalUrl(url: string) {
  if (!/^https?:\/\//i.test(url)) return null;

  try {
    return new URL(url).hostname ? url : null;
  } catch {
    return null;
  }
}

function ExternalConcertCard({ concert }: { concert: ExternalConcert }) {
  const detailUrl = safeExternalUrl(concert.detailUrl);
  const posterUrl = safeExternalUrl(concert.posterUrl ?? '');
  const [posterFailed, setPosterFailed] = useState(false);
  return (
    <li className="flex min-w-0 flex-col gap-2.5">
      <div className="aspect-[3/4] overflow-hidden bg-[#f5f5f7] dark:bg-[#1c1c1f]">
        {posterUrl && !posterFailed ? (
          <img
            src={posterUrl}
            alt={concert.title}
            loading="lazy"
            onError={() => setPosterFailed(true)}
            className="w-full h-full object-cover"
          />
        ) : (
          <span className={`grid size-full place-items-center border border-dashed border-[#c7c7cc] text-sm dark:border-[#595964] ${mutedClass}`}>포스터 없음</span>
        )}
      </div>
      <p className="self-start bg-[#f5f5f7] px-2 py-[3px] text-xs font-bold text-[#3a3a3c] dark:bg-[#1c1c1f] dark:text-[#c7c7cc]">
        {SOURCE_LABELS[concert.source]}
      </p>
      <h2 className="leading-[1.4] font-bold">{concert.title}</h2>
      <p className={`text-sm ${mutedClass}`}>{concert.venue ?? '장소 미정'}</p>
      <p className={`font-mono text-sm ${mutedClass}`}>{formatPeriod(concert.startDate, concert.endDate)}</p>
      <div className="mt-auto pt-1">
        {detailUrl ? (
          <a
            href={detailUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="flex min-h-11 items-center justify-center gap-1.5 border border-current px-2 text-center text-sm font-bold hover:bg-[#f5f5f7] dark:hover:bg-[#1c1c1f]"
          >
            예매처에서 보기
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="size-3.5 shrink-0">
              <path d="M7 17 17 7M9 7h8v8" />
            </svg>
          </a>
        ) : (
          <p className={`flex min-h-11 items-center text-sm ${mutedClass}`}>예매처 링크 없음</p>
        )}
      </div>
    </li>
  );
}

export default function ExternalConcerts() {
  const [source, setSource] = useState<ExternalConcertSource | undefined>(undefined);
  const [page, setPage] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    // A response for an older source/page must not overwrite the latest selection.
    let isLatestRequest = true;
    setState({ status: 'loading' });
    getExternalConcerts({ source, page, size: PAGE_SIZE })
      .then(
        (result): LoadState => ({ status: 'done', result }),
        (): LoadState => ({ status: 'error' }),
      )
      .then((next) => {
        if (isLatestRequest) {
          setState(next);
          if (next.status === 'done') setTotalPages(Math.max(next.result.totalPages, 1));
        }
      });
    return () => {
      isLatestRequest = false;
    };
  }, [source, page, attempt]);

  const selectSource = (next?: ExternalConcertSource) => {
    if (next !== source) setTotalPages(1);
    setSource(next);
    setPage(0);
  };

  const isLoading = state.status === 'loading';
  const concerts = state.status === 'done' ? state.result.content : [];
  const lastSeenBySource = state.status === 'done' ? state.result.lastSeenBySource : null;
  const visibleLastSeen = SOURCE_TABS.flatMap(({ source: candidate, label }) => {
    if (!candidate || (source && source !== candidate)) return [];
    const seenAt = lastSeenBySource?.[candidate];
    return seenAt ? [{ label, seenAt }] : [];
  });
  const hasNoCollector = source === 'NOL_TICKET' || source === 'INTERPARK';

  return (
    <section aria-labelledby="external-concerts-title" className="px-4 pt-8 pb-[72px] sm:px-8">
      <div className="mx-auto flex max-w-[1216px] flex-col gap-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 id="external-concerts-title" className="text-[32px] font-extrabold tracking-[-1px]">콘서트 모아보기</h1>
            <p className={`mt-2 text-[15px] ${mutedClass}`}>여러 예매처에 등록된 공연을 출처별로 모아 보여 줍니다. 예매는 각 예매처 페이지에서 합니다.</p>
          </div>
          <div className={`flex flex-col gap-1 text-[13px] ${mutedClass}`}>
            {visibleLastSeen.length > 0 && (
              <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                <span id="external-concerts-last-seen">마지막 확인</span>
                <ul aria-labelledby="external-concerts-last-seen" className="flex flex-wrap gap-x-3 gap-y-1">
                  {visibleLastSeen.map(({ label, seenAt }) => (
                    <li key={label}>
                      {label}{' '}
                      <time dateTime={seenAt} className="font-mono font-bold">{seenAt.slice(0, 16).replace('T', ' ')}</time>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <p>
              <span>수집 중: 멜론티켓, YES24</span>,{' '}
              <span>준비 중: NOL티켓, 인터파크</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] pb-4">
          <div role="group" aria-label="출처" className="flex flex-wrap gap-2">
            {SOURCE_TABS.map((tab) => {
              const selected = tab.source === source;
              return (
                <button
                  key={tab.label}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => selectSource(tab.source)}
                  className={`${controlClass} transition-colors ${
                    selected
                      ? 'border-[#0a0a0a] bg-[#0a0a0a] font-bold text-white dark:border-white dark:bg-white dark:text-[#0a0a0a]'
                      : `${neutralControlClass} text-[#3a3a3c] hover:bg-[#f5f5f7] dark:text-[#c7c7cc] dark:hover:bg-[#1c1c1f]`
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
          <p className={`text-sm ${mutedClass}`}>공연 시작일 순, 한 페이지 {PAGE_SIZE}건</p>
        </div>

        {isLoading && (
          <div role="status" className="grid max-w-md gap-2.5 border border-[var(--color-border)] p-5">
            <p className="text-sm font-bold">불러오는 중</p>
            <div aria-hidden="true" className="grid grid-cols-3 gap-2.5">
              <div className="aspect-[3/4] bg-[var(--color-surface-2)]" />
              <div className="aspect-[3/4] bg-[var(--color-surface-2)]" />
              <div className="aspect-[3/4] bg-[var(--color-surface-2)]" />
            </div>
            <div aria-hidden="true" className="h-2.5 w-[70%] bg-[var(--color-surface-2)]" />
          </div>
        )}
        {state.status === 'error' && (
          <div className="flex flex-col items-center gap-3 border border-[var(--color-border)] px-6 py-14 text-center">
            <p role="alert" className="font-bold text-[#c20033] dark:text-[#ff3b6b]">공연을 불러오지 못했습니다</p>
            <button
              type="button"
              onClick={() => setAttempt((count) => count + 1)}
              className={solidButtonClass}
            >
              다시 시도
            </button>
          </div>
        )}
        {state.status === 'done' && concerts.length === 0 && (
          <div role="status" className="flex flex-col items-center gap-2.5 border border-dashed border-[#c7c7cc] px-6 py-14 text-center dark:border-[#595964]">
            <p className="text-lg font-bold">수집된 공연이 없습니다</p>
            {hasNoCollector && (
              <p className={`text-sm ${mutedClass}`}>이 예매처는 아직 수집기가 없습니다. 다른 출처를 선택하세요.</p>
            )}
          </div>
        )}
        {concerts.length > 0 && (
          <ul aria-label="외부 공연 목록" className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,260px),1fr))] gap-6">
            {concerts.map((concert) => (
              <ExternalConcertCard key={concert.id} concert={concert} />
            ))}
          </ul>
        )}

        <nav aria-label="페이지" className="flex items-center justify-center gap-4 pt-2">
          <button
            type="button"
            disabled={isLoading || page === 0}
            onClick={() => setPage((current) => current - 1)}
            className={`${controlClass} ${neutralControlClass} enabled:hover:bg-[var(--color-surface)] disabled:opacity-40`}
          >
            이전
          </button>
          <span className="font-mono text-[15px]">
            {page + 1} / {totalPages}
          </span>
          <button
            type="button"
            disabled={isLoading || page + 1 >= totalPages}
            onClick={() => setPage((current) => current + 1)}
            className={`${controlClass} ${neutralControlClass} enabled:hover:bg-[var(--color-surface)] disabled:opacity-40`}
          >
            다음
          </button>
        </nav>
      </div>
    </section>
  );
}
