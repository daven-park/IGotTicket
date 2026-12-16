import { useEffect, useState } from 'react';
import { getExternalConcerts } from '../api/externalConcert';
import type { ExternalConcert, ExternalConcertSource } from '../types/externalConcert';

const SOURCE_LABELS: Record<ExternalConcertSource, string> = {
  MELON_TICKET: '멜론티켓',
  YES24: 'YES24',
  NOL_TICKET: 'NOL티켓',
  INTERPARK: '인터파크',
};

const seoulDate = new Intl.DateTimeFormat('en-US', {
  timeZone: 'Asia/Seoul',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

function todayInSeoul() {
  const { year, month, day } = Object.fromEntries(
    seoulDate.formatToParts(new Date()).map(({ type, value }) => [type, value]),
  );
  return `${year}-${month}-${day}`;
}

function upcomingRange() {
  const startFrom = todayInSeoul();
  const end = new Date(startFrom);
  end.setUTCDate(end.getUTCDate() + 5);
  return { startFrom, startTo: end.toISOString().slice(0, 10) };
}

const controlClass = 'grid size-11 place-items-center border border-[#595964] hover:border-white';

function isExternalUrl(url: string) {
  if (!/^https?:\/\//i.test(url)) return false;

  try {
    return Boolean(new URL(url).hostname);
  } catch {
    return false;
  }
}

function ConcertSlide({ concert }: { concert: ExternalConcert }) {
  const [posterFailed, setPosterFailed] = useState(false);
  const posterUrl = concert.posterUrl ?? '';
  // Both values are calendar dates. Parsing them as UTC avoids local offsets in the difference.
  const days = (Date.parse(concert.startDate) - Date.parse(todayInSeoul())) / 86_400_000;
  const reason = days === 0 ? 'D-0, 오늘 공연' : days === 1 ? 'D-1, 내일 공연' : `D${days < 0 ? '+' : '-'}${Math.abs(days)}`;

  return (
    <div role="group" aria-roledescription="slide" aria-label={concert.title} className="flex flex-col gap-4 sm:flex-row sm:gap-9">
      <div className="flex aspect-[3/4] w-36 max-w-full shrink-0 items-center justify-center overflow-hidden bg-[#27272f] sm:w-60">
        {isExternalUrl(posterUrl) && !posterFailed ? (
          <img
            src={posterUrl}
            alt={concert.title}
            className="size-full object-cover"
            onError={() => setPosterFailed(true)}
          />
        ) : (
          <span className="text-sm text-[#c7c7cc]">포스터 없음</span>
        )}
      </div>
      <div className="flex min-w-0 flex-1 flex-col justify-center gap-3.5">
        <p className="text-sm font-bold text-[#ff3b6b]">{reason}</p>
        <h3 className="text-2xl leading-tight font-extrabold tracking-[-1px] sm:text-[34px]">{concert.title}</h3>
        <p className="text-[#c7c7cc]">
          <span>{concert.venue ?? '장소 미정'}</span>,{' '}
          <span className="font-mono">
            <time dateTime={concert.startDate}>{concert.startDate.replace(/-/g, '.')}</time>
            {concert.startDate !== concert.endDate && (
              <> ~ <time dateTime={concert.endDate}>{concert.endDate.replace(/-/g, '.')}</time></>
            )}
          </span>
        </p>
        <p className="text-sm text-[#a1a1a6]">{SOURCE_LABELS[concert.source]}에서 예매</p>
        {isExternalUrl(concert.detailUrl) && (
          <a
            href={concert.detailUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-1.5 inline-flex min-h-11 items-center gap-1.5 self-start bg-white px-[22px] py-3 text-[15px] font-extrabold text-[#0a0a0a] hover:bg-[#e0e0e0]"
          >
            예매처에서 보기
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="size-3.5 shrink-0">
              <path d="M7 17 17 7M9 7h8v8" />
            </svg>
          </a>
        )}
      </div>
    </div>
  );
}

export default function ConcertCarousel() {
  const [items, setItems] = useState<ExternalConcert[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const count = items.length;

  useEffect(() => {
    let mounted = true;
    getExternalConcerts({ page: 0, size: 10, ...upcomingRange() }).then(
      ({ content }) => { if (mounted) setItems(content); },
      () => { /* A failed request leaves the banner hidden. */ },
    );
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    if (paused || count < 2) return;

    const timer = window.setInterval(() => {
      setActiveIndex((index) => (index + 1) % count);
    }, 5000);
    return () => window.clearInterval(timer);
  }, [count, paused]);

  if (!count) return null;

  const active = items[activeIndex];

  return (
    <section
      aria-labelledby="concert-carousel-title"
      aria-roledescription="carousel"
      className="bg-[#0a0a0b] px-4 pt-9 pb-6 text-white sm:px-8"
    >
      <div className="mx-auto flex max-w-[1216px] flex-col gap-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="concert-carousel-title" className="text-[22px] font-extrabold">추천 콘서트</h2>
            <span className="bg-white px-2.5 py-1 text-[13px] font-bold text-[#0a0a0b]">5일 안에 시작</span>
            <span className="text-[13px] text-[#a1a1a6]">오늘부터 5일 안에 공연이 시작하는 순</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              className={controlClass}
              type="button"
              aria-label="이전 추천"
              onClick={() => setActiveIndex((index) => (index + count - 1) % count)}
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="size-[18px]">
                <path d="m15 6-6 6 6 6" />
              </svg>
            </button>
            <button
              className={controlClass}
              type="button"
              aria-label={paused ? '자동 넘김 재생' : '자동 넘김 일시정지'}
              onClick={() => setPaused((value) => !value)}
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" className="size-4">
                {paused
                  ? <path fill="currentColor" d="M7 5v14l12-7z" />
                  : <path fill="none" stroke="currentColor" strokeWidth="2.5" d="M8 5v14M16 5v14" />}
              </svg>
            </button>
            <button
              className={controlClass}
              type="button"
              aria-label="다음 추천"
              onClick={() => setActiveIndex((index) => (index + 1) % count)}
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="size-[18px]">
                <path d="m9 6 6 6-6 6" />
              </svg>
            </button>
            <span className="min-w-11 text-right font-mono text-sm text-[#c7c7cc]">{activeIndex + 1} / {count}</span>
          </div>
        </div>
        <div aria-live={paused ? 'polite' : 'off'} onFocus={() => setPaused(true)}>
          <ConcertSlide key={active.id} concert={active} />
        </div>
        <div role="group" aria-label="추천 선택" className="flex flex-wrap gap-x-2">
          {items.map((item, index) => (
            <button
              key={item.id}
              type="button"
              aria-label={`${index + 1}번째 추천`}
              aria-current={index === activeIndex ? true : undefined}
              onClick={() => setActiveIndex(index)}
              className="grid size-11 place-items-center"
            >
              <span className={`h-1 w-full ${index === activeIndex ? 'bg-white' : 'bg-[#3a3a3c]'}`} />
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
