import { useEffect, useState } from 'react';
import { getExternalConcerts } from '../api/externalConcert';
import { PageResponse } from '../types/common';
import { ExternalConcert, ExternalConcertSource } from '../types/externalConcert';

const PAGE_SIZE = 20;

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
  | { status: 'done'; result: PageResponse<ExternalConcert> };

/** "2026-12-25" → "2026.12.25"; a one-day run shows a single date (AGG-15). */
function formatPeriod(startDate: string, endDate: string) {
  const dotted = (date: string) => date.split('-').join('.');
  return startDate === endDate ? dotted(startDate) : `${dotted(startDate)} ~ ${dotted(endDate)}`;
}

/** Collected URLs are external data: only http(s) links are rendered, so javascript: or data: never become clickable. */
function safeExternalUrl(url: string) {
  return /^https?:\/\//i.test(url) ? url : null;
}

function ExternalConcertCard({ concert }: { concert: ExternalConcert }) {
  const detailUrl = safeExternalUrl(concert.detailUrl);
  const posterUrl = safeExternalUrl(concert.posterUrl ?? '');
  const [posterFailed, setPosterFailed] = useState(false);
  return (
    <li className="flex gap-4 border-b border-[#f0f0f0] dark:border-[#1c1c1f] py-4">
      <div className="w-20 flex-shrink-0 aspect-[3/4] bg-[#f0f0f0] dark:bg-[#1c1c1f] overflow-hidden flex items-center justify-center">
        {posterUrl && !posterFailed ? (
          <img
            src={posterUrl}
            alt={concert.title}
            loading="lazy"
            onError={() => setPosterFailed(true)}
            className="w-full h-full object-cover"
          />
        ) : (
          <span className="text-[10px] text-[#8e8e93]">포스터 없음</span>
        )}
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-[10px] font-bold tracking-widest text-[#e8003d] dark:text-[#ff2d55]">
          {SOURCE_LABELS[concert.source]}
        </p>
        <h3 className="mt-1 text-sm font-bold text-[#0a0a0a] dark:text-white">{concert.title}</h3>
        <p className="mt-1 text-xs text-[#8e8e93]">{concert.venue ?? '장소 미정'}</p>
        <p className="text-xs text-[#8e8e93]">{formatPeriod(concert.startDate, concert.endDate)}</p>
        {detailUrl ? (
          <a
            href={detailUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-2 inline-block text-xs font-bold text-[#e8003d] dark:text-[#ff2d55] hover:underline"
          >
            예매처에서 보기
          </a>
        ) : (
          <p className="mt-2 text-xs text-[#c8c8c8] dark:text-[#5a5a5e]">예매처 링크 없음</p>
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

  return (
    <div className="mx-auto max-w-4xl px-4 sm:px-6 py-10">
      <h1 className="font-display text-3xl font-bold text-[#0a0a0a] dark:text-white">다른 예매처 공연</h1>
      <p className="mt-2 text-xs text-[#8e8e93]">외부 예매처 정보이며 예매는 각 사이트에서 진행됩니다.</p>

      <div className="mt-6 flex flex-wrap gap-2">
        {SOURCE_TABS.map((tab) => {
          const selected = tab.source === source;
          return (
            <button
              key={tab.label}
              type="button"
              aria-pressed={selected}
              onClick={() => selectSource(tab.source)}
              className={`px-3 py-1.5 text-xs font-bold border transition-colors ${
                selected
                  ? 'bg-[#e8003d] dark:bg-[#ff2d55] border-[#e8003d] dark:border-[#ff2d55] text-white'
                  : 'border-[#e5e5e5] dark:border-[#2c2c2e] text-[#0a0a0a] dark:text-white'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div className="mt-6">
        {state.status === 'loading' && <p className="py-16 text-center text-sm text-[#8e8e93]">불러오는 중</p>}
        {state.status === 'error' && (
          <div className="py-16 text-center">
            <p className="mb-4 text-sm text-[#8e8e93]">공연을 불러오지 못했습니다</p>
            <button
              type="button"
              onClick={() => setAttempt((count) => count + 1)}
              className="px-5 py-2 text-sm text-[#e8003d] dark:text-[#ff2d55] border border-[#e8003d] dark:border-[#ff2d55]"
            >
              다시 시도
            </button>
          </div>
        )}
        {state.status === 'done' && state.result.content.length === 0 && (
          <p className="py-16 text-center text-sm text-[#8e8e93]">수집된 공연이 없습니다</p>
        )}
        {state.status === 'done' && state.result.content.length > 0 && (
          <ul aria-label="외부 공연 목록">
            {state.result.content.map((concert) => (
              <ExternalConcertCard key={concert.id} concert={concert} />
            ))}
          </ul>
        )}
      </div>

      <div className="mt-6 flex items-center justify-center gap-4 text-xs">
        <button
          type="button"
          disabled={isLoading || page === 0}
          onClick={() => setPage((current) => current - 1)}
          className="px-3 py-1.5 border border-[#e5e5e5] dark:border-[#2c2c2e] disabled:opacity-40"
        >
          이전
        </button>
        <span className="text-[#8e8e93]">
          {page + 1} / {totalPages}
        </span>
        <button
          type="button"
          disabled={isLoading || page + 1 >= totalPages}
          onClick={() => setPage((current) => current + 1)}
          className="px-3 py-1.5 border border-[#e5e5e5] dark:border-[#2c2c2e] disabled:opacity-40"
        >
          다음
        </button>
      </div>
    </div>
  );
}
