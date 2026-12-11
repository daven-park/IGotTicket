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

function upcomingRange() {
  const { year, month, day } = Object.fromEntries(
    seoulDate.formatToParts(new Date()).map(({ type, value }) => [type, value]),
  );
  const startFrom = `${year}-${month}-${day}`;
  const end = new Date(`${startFrom}T00:00:00Z`);
  end.setUTCDate(end.getUTCDate() + 5);
  return { startFrom, startTo: end.toISOString().slice(0, 10) };
}

const externalUrl = /^https?:\/\//i;
const controlClass = 'min-h-9 border border-white/30 px-3 text-sm font-bold hover:border-white';

function ConcertSlide({ concert }: { concert: ExternalConcert }) {
  const [posterFailed, setPosterFailed] = useState(false);
  const posterUrl = concert.posterUrl ?? '';

  return (
    <div className="flex items-start gap-4 sm:items-center sm:gap-6">
      <div className="flex aspect-[3/4] w-20 shrink-0 items-center justify-center overflow-hidden bg-white/10 sm:w-32">
        {externalUrl.test(posterUrl) && !posterFailed ? (
          <img
            src={posterUrl}
            alt={concert.title}
            className="size-full object-cover"
            onError={() => setPosterFailed(true)}
          />
        ) : (
          <span className="text-xs text-white/70">포스터 없음</span>
        )}
      </div>
      <div className="min-w-0">
        <p className="text-xs font-bold text-white/75">{SOURCE_LABELS[concert.source]}</p>
        <h3 className="mt-1 font-display text-xl font-bold sm:text-3xl">{concert.title}</h3>
        <p className="mt-2 text-sm text-white/85">{concert.venue ?? '장소 미정'}</p>
        <time className="text-sm text-white/85" dateTime={concert.startDate}>
          {concert.startDate.replace(/-/g, '.')}
        </time>
        {externalUrl.test(concert.detailUrl) && (
          <a
            href={concert.detailUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-3 table bg-[#e8003d] px-3 py-2 text-xs font-bold hover:underline"
          >
            예매처에서 보기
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
      aria-label="5일 안에 시작하는 공연"
      className="mx-auto max-w-4xl px-4 pt-6 sm:px-6"
    >
      <div className="border-t-2 border-[#e8003d] bg-black p-4 text-white sm:p-6">
        <h2 className="mb-4 text-sm font-bold">5일 안에 시작하는 공연</h2>
        <ConcertSlide key={active.id} concert={active} />
        <div className="mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 sm:mt-6">
          <div className="flex gap-2">
            <button className={controlClass} type="button" onClick={() => setPaused((value) => !value)}>
              {paused ? '재생' : '정지'}
            </button>
            <button
              className={controlClass}
              type="button"
              onClick={() => setActiveIndex((index) => (index + count - 1) % count)}
            >
              이전
            </button>
            <button
              className={controlClass}
              type="button"
              onClick={() => setActiveIndex((index) => (index + 1) % count)}
            >
              다음
            </button>
          </div>
          <div className="flex flex-wrap">
            {items.map((item, index) => (
              <button
                key={item.id}
                type="button"
                aria-label={`${index + 1}번째 공연`}
                aria-current={index === activeIndex ? true : undefined}
                onClick={() => setActiveIndex(index)}
                className="grid size-7 place-items-center"
              >
                <span className={`size-2 rounded-full ${index === activeIndex ? 'bg-[#e8003d]' : 'bg-white/55'}`} />
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
