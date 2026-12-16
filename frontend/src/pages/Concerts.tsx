import { Link } from 'react-router-dom';
import ConcertCarousel from '../components/ConcertCarousel';
import { features } from '../config/features';
import ExternalConcerts from './ExternalConcerts';

export default function Concerts() {
  if (!features.externalConcerts) {
    return (
      <div className="font-logo wrap-anywhere">
        <section className="bg-[#0a0a0b] px-4 py-10 text-white sm:px-8 sm:py-14">
          <div className="mx-auto flex max-w-[1216px] flex-col gap-3">
            <p className="text-[13px] font-bold tracking-[4px] text-[#ff3b6b]">LIVE CONCERTS</p>
            <h1 className="text-3xl font-extrabold tracking-[-1.5px] sm:text-[44px]">콘서트 모아보기</h1>
            <p className="text-[#c7c7cc]">여러 예매처에 등록된 공연을 출처별로 모아 보여 줍니다. 예매는 각 예매처 페이지에서 합니다.</p>
          </div>
        </section>
        <section aria-labelledby="concerts-coming-soon" className="px-4 pt-10 pb-[72px] sm:px-8 sm:pt-14">
          <div className="mx-auto flex max-w-[720px] flex-col items-center gap-3.5 border border-dashed border-[#c7c7cc] p-6 text-center sm:p-10">
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="size-10 text-[var(--color-primary)]">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 7v5l3 2" />
            </svg>
            <h2 id="concerts-coming-soon" className="text-2xl font-extrabold">준비 중입니다</h2>
            <p className="text-[15px] leading-[1.7] text-[#555555] dark:text-[#c7c7cc]">
              외부 예매처 공연 수집 기능이 이 환경에서 꺼져 있습니다. 수집이 켜지면 출처별 공연 목록이 이 자리에 표시됩니다.
            </p>
            <Link to="/" className="mt-2 inline-flex min-h-11 items-center bg-[#0a0a0a] px-7 py-3 text-[15px] font-bold text-white hover:bg-[#3a3a3c] dark:bg-white dark:text-[#0a0a0a]">
              티켓팅 연습하러 가기
            </Link>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="font-logo wrap-anywhere">
      <ConcertCarousel />
      <ExternalConcerts />
    </div>
  );
}
