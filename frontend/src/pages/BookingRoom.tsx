import { useState, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { useSeatPricing } from '../hooks/useSeatPricing';
import SeatPriceLabel from '../components/SeatPriceLabel';
import { Concert, Seat } from '../types/concert';
import { getConcertById, getSeats } from '../api/concert';
import { createBooking } from '../api/booking';

type Step = 'DATE_SELECT' | 'SEAT_SELECT' | 'ORDER_CONFIRM' | 'PAYMENT' | 'COMPLETE';
type SectionId = 'A' | 'B' | 'C' | 'D';
type PaymentMethod = 'card' | 'bank' | 'kakao' | 'toss';

const STEP_ORDER: Step[] = ['DATE_SELECT', 'SEAT_SELECT', 'ORDER_CONFIRM', 'PAYMENT', 'COMPLETE'];
const STEP_LABELS: Record<Step, string> = {
  DATE_SELECT: '날짜 선택',
  SEAT_SELECT: '좌석 선택',
  ORDER_CONFIRM: '주문 확인',
  PAYMENT: '결제',
  COMPLETE: '예매 완료',
};

type SectionMeta = {
  label: string;
  idleClass: string;
  idleBg: string;
  activeClass: string;
  textClass: string;
};

const SECTION_META: Record<SectionId, SectionMeta> = {
  A: {
    label: 'A구역', 
    idleClass: 'border-[#e8003d]/30 dark:border-[#ff2d55]/30 hover:border-[#e8003d]/70 dark:hover:border-[#ff2d55]/70',
    idleBg:   'bg-[#e8003d]/5 dark:bg-[#ff2d55]/8',
    activeClass: 'border-[#e8003d] dark:border-[#ff2d55] bg-[#e8003d]/12 dark:bg-[#ff2d55]/18',
    textClass: 'text-[#e8003d] dark:text-[#ff2d55]',
  },
  B: {
    label: 'B구역', 
    idleClass: 'border-rose-400/30 dark:border-rose-500/30 hover:border-rose-400/70 dark:hover:border-rose-500/70',
    idleBg:   'bg-rose-500/5 dark:bg-rose-400/8',
    activeClass: 'border-rose-500 dark:border-rose-400 bg-rose-500/12 dark:bg-rose-400/18',
    textClass: 'text-rose-500 dark:text-rose-400',
  },
  C: {
    label: 'C구역', 
    idleClass: 'border-blue-400/30 dark:border-blue-500/30 hover:border-blue-400/70 dark:hover:border-blue-500/70',
    idleBg:   'bg-blue-500/5 dark:bg-blue-400/8',
    activeClass: 'border-blue-500 dark:border-blue-400 bg-blue-500/12 dark:bg-blue-400/18',
    textClass: 'text-blue-500 dark:text-blue-400',
  },
  D: {
    label: 'D구역', 
    idleClass: 'border-emerald-400/30 dark:border-emerald-500/30 hover:border-emerald-400/70 dark:hover:border-emerald-500/70',
    idleBg:   'bg-emerald-500/5 dark:bg-emerald-400/8',
    activeClass: 'border-emerald-500 dark:border-emerald-400 bg-emerald-500/12 dark:bg-emerald-400/18',
    textClass: 'text-emerald-500 dark:text-emerald-400',
  },
};

// 17×17 QR code placeholder (finder patterns in corners + pseudo-data)
const QR_GRID = [
  [1,1,1,1,1,1,1,0,1,0,1,0,1,1,1,1,1],
  [1,0,0,0,0,0,1,0,0,1,0,1,1,0,0,0,1],
  [1,0,1,1,1,0,1,0,1,0,1,0,1,0,1,0,1],
  [1,0,1,1,1,0,1,0,0,1,0,1,1,0,1,0,1],
  [1,0,0,0,0,0,1,0,1,0,0,0,1,0,0,0,1],
  [1,1,1,1,1,1,1,0,1,0,1,0,1,1,1,1,1],
  [0,0,0,0,0,0,0,0,1,1,0,1,0,0,0,0,0],
  [0,1,0,1,1,0,1,1,1,0,1,0,1,0,1,1,0],
  [1,0,1,0,0,1,0,1,1,1,0,1,0,1,0,0,1],
  [0,1,0,1,0,1,1,0,0,0,1,0,1,0,1,1,0],
  [1,0,1,0,1,0,0,1,1,1,0,1,0,0,0,0,1],
  [0,0,0,0,0,0,1,0,0,0,1,0,0,1,0,1,0],
  [1,1,1,1,1,1,0,1,1,0,0,1,1,0,1,0,1],
  [1,0,0,0,0,1,0,0,0,1,0,0,1,0,0,0,1],
  [1,0,1,1,0,1,0,1,1,0,1,0,1,0,1,0,1],
  [1,0,0,0,0,1,0,0,0,1,0,1,1,0,0,0,1],
  [1,1,1,1,1,1,1,0,1,0,1,0,0,1,0,1,1],
];

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('ko-KR', {
    year: 'numeric', month: 'long', day: 'numeric', weekday: 'long',
  });
}
function formatTime(dateStr: string) {
  return new Date(dateStr).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' });
}

// ---- StepProgressBar ----
function StepProgressBar({ step }: { step: Step }) {
  const currentIdx = STEP_ORDER.indexOf(step);
  return (
    <div className="border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-white dark:bg-[#0a0a0b]">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 py-4">
        <div className="flex items-center justify-center">
          {STEP_ORDER.map((s, idx) => (
            <div key={s} className="flex items-center">
              <div className="flex flex-col items-center gap-1.5">
                <div className={`w-7 h-7 flex items-center justify-center text-xs font-bold transition-all ${
                  idx < currentIdx
                    ? 'bg-[#e8003d] dark:bg-[#ff2d55] text-white'
                    : idx === currentIdx
                    ? 'bg-[#e8003d] dark:bg-[#ff2d55] text-white ring-2 ring-[#e8003d]/20 dark:ring-[#ff2d55]/20 ring-offset-2 ring-offset-white dark:ring-offset-[#0a0a0b]'
                    : 'bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93]'
                }`}>
                  {idx < currentIdx ? (
                    <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                    </svg>
                  ) : (
                    idx + 1
                  )}
                </div>
                <span className={`text-[10px] font-medium whitespace-nowrap ${
                  idx === currentIdx
                    ? 'text-[#e8003d] dark:text-[#ff2d55]'
                    : idx < currentIdx
                    ? 'text-[#8e8e93]'
                    : 'text-[#c8c8c8] dark:text-[#3a3a3e]'
                }`}>
                  {STEP_LABELS[s]}
                </span>
              </div>
              {idx < STEP_ORDER.length - 1 && (
                <div className={`w-10 sm:w-16 h-px mx-1 mb-5 transition-all ${
                  idx < currentIdx ? 'bg-[#e8003d] dark:bg-[#ff2d55]' : 'bg-[#e0e0e0] dark:bg-[#2a2a2e]'
                }`} />
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ---- ConcertInfoBar ----
function ConcertInfoBar({ concert }: { concert: Concert }) {
  return (
    <div className="sticky top-14 z-30 border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-white/95 dark:bg-[#0a0a0b]/95 backdrop-blur-sm">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 py-3 flex items-center gap-6 min-w-0">
        <div className="flex-1 min-w-0 flex items-center gap-2 flex-wrap">
          <span className="text-[10px] font-bold text-[#e8003d] dark:text-[#ff2d55] uppercase tracking-widest shrink-0">
            {concert.artist}
          </span>
          <span className="text-[#c8c8c8] dark:text-[#3a3a3e] text-xs">|</span>
          <h2 className="font-bold text-[#0a0a0a] dark:text-white text-sm truncate">{concert.title}</h2>
        </div>
        <div className="hidden sm:flex items-center gap-4 text-xs text-[#8e8e93] shrink-0">
          <span>{formatDate(concert.concertDate)}</span>
          <span className="text-[#e0e0e0] dark:text-[#2a2a2e]">|</span>
          <span>{concert.venue}</span>
        </div>
      </div>
    </div>
  );
}

// ---- DateSelectStep ----
function DateSelectStep({ concert, onNext }: { concert: Concert; onNext: () => void }) {
  const [selected, setSelected] = useState(false);
  return (
    <div className="max-w-lg mx-auto space-y-8 py-4">
      <div>
        <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em] mb-6">날짜 / 회차 선택</p>

        <div className="flex items-baseline gap-3 mb-6">
          <span className="text-3xl font-black text-[#0a0a0a] dark:text-white">
            {new Date(concert.concertDate).toLocaleDateString('ko-KR', { month: 'long' })}
          </span>
          <span className="text-sm text-[#8e8e93]">
            {new Date(concert.concertDate).getFullYear()}
          </span>
        </div>

        <button
          onClick={() => setSelected(true)}
          className={`w-full text-left border p-5 transition-all duration-200 ${
            selected
              ? 'border-[#e8003d] dark:border-[#ff2d55] bg-[#e8003d]/5 dark:bg-[#ff2d55]/10'
              : 'border-[#e0e0e0] dark:border-[#2a2a2e] hover:border-[#8e8e93] dark:hover:border-[#5a5a5e]'
          }`}
        >
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-2 mb-3">
                <span className={`text-[10px] font-bold px-2 py-0.5 ${
                  selected
                    ? 'bg-[#e8003d] dark:bg-[#ff2d55] text-white'
                    : 'bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93]'
                }`}>
                  1회차
                </span>
                <span className="text-xs text-[#8e8e93]">전석 개방</span>
              </div>
              <p className="text-lg font-bold text-[#0a0a0a] dark:text-white mb-1">
                {new Date(concert.concertDate).toLocaleDateString('ko-KR', {
                  month: 'long', day: 'numeric', weekday: 'short',
                })}
              </p>
              <p className="text-3xl font-black text-[#0a0a0a] dark:text-white">
                {formatTime(concert.concertDate)}
              </p>
            </div>
            <div className={`w-6 h-6 mt-1 flex items-center justify-center ${
              selected ? 'bg-[#e8003d] dark:bg-[#ff2d55]' : 'border-2 border-[#e0e0e0] dark:border-[#2a2a2e]'
            }`}>
              {selected && (
                <svg className="w-3.5 h-3.5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                </svg>
              )}
            </div>
          </div>
          <div className="mt-4 pt-4 border-t border-[#e0e0e0] dark:border-[#1c1c1f] flex gap-6 text-xs text-[#8e8e93]">
            <div>
              <span className="font-semibold text-[#0a0a0a] dark:text-white mr-1.5">장소</span>
              {concert.venue}
            </div>
            <div>
              <span className="font-semibold text-[#0a0a0a] dark:text-white mr-1.5">잔여석</span>
              <span className={concert.availableSeats < 200 ? 'text-[#e8003d] dark:text-[#ff2d55]' : ''}>
                {concert.availableSeats.toLocaleString()}석
              </span>
            </div>
          </div>
        </button>

        <p className="text-xs text-[#8e8e93] mt-3">※ 1인당 최대 4매까지 예매 가능합니다.</p>
      </div>

      <button
        onClick={onNext}
        disabled={!selected}
        className="w-full py-4 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-40 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
      >
        좌석 선택 →
      </button>
    </div>
  );
}

// ---- VenueMap ----
function VenueMap({
  concert, selectedSection, onSelect,
}: {
  concert: Concert;
  selectedSection: SectionId | null;
  onSelect: (id: SectionId) => void;
}) {
  const pricing = useSeatPricing(concert.id);
  const ZoneBtn = ({ id, className = '' }: { id: SectionId; className?: string }) => {
    const meta = SECTION_META[id];
    const sectionSeats = pricing.seats?.filter(seat => seat.section === id) ?? null;
    const grades = sectionSeats === null ? '—' : [...new Set(sectionSeats.map(seat => seat.grade))].join(', ') || '—';
    const isSelected = selectedSection === id;
    return (
      <button
        onClick={() => onSelect(id)}
        className={`border p-3 text-left transition-all duration-150 ${className} ${
          isSelected ? meta.activeClass : `${meta.idleClass} ${meta.idleBg}`
        }`}
      >
        <div className="flex items-center justify-between mb-1">
          <span className={`text-xs font-bold ${isSelected ? meta.textClass : 'text-[#0a0a0a] dark:text-white'}`}>
            {meta.label}
          </span>
          <span className={`text-[9px] font-bold px-1.5 py-0.5 border ${
            isSelected ? `${meta.textClass} border-current` : `${meta.textClass} border-current opacity-70`
          }`}>
            {grades}
          </span>
        </div>
        <p className={`text-[11px] font-semibold ${meta.textClass} ${isSelected ? '' : 'opacity-80'}`}>
          <SeatPriceLabel seats={sectionSeats} failed={pricing.failed} />
        </p>
      </button>
    );
  };

  return (
    <div className="bg-[#f7f7f7] dark:bg-[#0f0f12] border border-[#e0e0e0] dark:border-[#1c1c1f] p-5 select-none">
      <div className="flex justify-center mb-3">
        <div className="bg-[#e0e0e0] dark:bg-[#2a2a2e] text-[#8e8e93] text-[10px] font-bold tracking-[0.3em] px-20 py-2">
          STAGE
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <div className="flex justify-center">
          <ZoneBtn id="A" className="w-44" />
        </div>
        <div className="flex gap-1.5">
          <ZoneBtn id="B" className="flex-1" />
          <div className="w-44 border border-dashed border-[#e0e0e0] dark:border-[#2a2a2e] flex items-center justify-center py-3">
            <span className="text-[9px] font-bold tracking-[0.2em] text-[#c8c8c8] dark:text-[#3a3a3e] uppercase">Floor</span>
          </div>
          <ZoneBtn id="B" className="flex-1" />
        </div>
        <ZoneBtn id="C" className="w-full" />
        <ZoneBtn id="D" className="w-full" />
      </div>

      <div className="flex justify-between mt-3 text-[9px] text-[#c8c8c8] dark:text-[#3a3a3e]">
        <span>↑ 무대 방향</span>
        <span>후면 →</span>
      </div>
    </div>
  );
}

// ---- SeatSelectStep ----
function SeatSelectStep({
  concert, selectedSection, seats, loadingSeats, seatError, selectedSeat,
  onSelectSection, onSelectSeat,
}: {
  concert: Concert;
  selectedSection: SectionId | null;
  seats: Seat[];
  loadingSeats: boolean;
  seatError: string | null;
  selectedSeat: Seat | null;
  onSelectSection: (id: SectionId) => void;
  onSelectSeat: (seat: Seat) => void;
}) {
  const seatsByRow = seats.reduce<Record<string, Seat[]>>((acc, s) => {
    if (!acc[s.row]) acc[s.row] = [];
    acc[s.row].push(s);
    return acc;
  }, {});
  const sortedRows = Object.keys(seatsByRow).sort((a, b) =>
    a.localeCompare(b, undefined, { numeric: true })
  );

  return (
    <div className="space-y-5">
      <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em]">구역 선택</p>
      <VenueMap concert={concert} selectedSection={selectedSection} onSelect={onSelectSection} />

      {selectedSection && (
        <div>
          <div className="flex items-center justify-between mb-3">
            <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em]">
              {SECTION_META[selectedSection].label} 좌석 선택
            </p>
          </div>

          <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-4">
            <div className="text-center mb-4">
              <div className="inline-block bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93] text-[9px] font-bold tracking-widest px-10 py-1.5">
                STAGE
              </div>
            </div>

            {loadingSeats ? (
              <div className="flex justify-center py-10">
                <div className="w-8 h-8 rounded-full border-2 border-[#e0e0e0] dark:border-[#2a2a2e] border-t-[#e8003d] dark:border-t-[#ff2d55] animate-spin" />
              </div>
            ) : seatError ? (
              <p className="py-10 text-center text-sm text-red-500">{seatError}</p>
            ) : (
              <div className="space-y-2 overflow-x-auto">
                {sortedRows.map(row => (
                  <div key={row} className="flex items-center gap-2">
                    <span className="text-[10px] text-[#8e8e93] w-5 text-right shrink-0 font-mono">{row}</span>
                    <div className="flex gap-1.5">
                      {seatsByRow[row]
                        .sort((a, b) => a.number - b.number)
                        .map(seat => {
                          const isSelected = selectedSeat?.id === seat.id;
                          const unavailable = seat.status !== 'AVAILABLE';
                          return (
                            <button
                              key={seat.id}
                              disabled={unavailable}
                              onClick={() => !unavailable && onSelectSeat(seat)}
                              title={`${row}행 ${seat.number}번 — ${seat.price.toLocaleString()}원`}
                              className={`w-8 h-8 text-[10px] font-mono font-bold transition-all duration-100 ${
                                unavailable
                                  ? 'bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#c8c8c8] dark:text-[#3a3a3e] cursor-not-allowed'
                                  : isSelected
                                  ? 'bg-[#e8003d] dark:bg-[#ff2d55] text-white scale-110 shadow-md'
                                  : 'bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#666] dark:text-[#8e8e93] hover:bg-[#e8003d]/20 dark:hover:bg-[#ff2d55]/20 hover:text-[#e8003d] dark:hover:text-[#ff2d55] hover:scale-110 cursor-pointer'
                              }`}
                            >
                              {seat.number}
                            </button>
                          );
                        })}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {!loadingSeats && !seatError && seats.length > 0 && (
              <div className="mt-4 pt-3 border-t border-[#f0f0f0] dark:border-[#1c1c1f] space-y-3">
                <div className="flex gap-5 justify-center text-[10px] text-[#8e8e93]">
                  <div className="flex items-center gap-1.5">
                    <div className="w-4 h-4 bg-[#f0f0f0] dark:bg-[#1c1c1f] border border-[#e0e0e0] dark:border-[#2a2a2e]" />
                    선택 가능
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div className="w-4 h-4 bg-[#e8003d] dark:bg-[#ff2d55]" />
                    선택됨
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div className="w-4 h-4 bg-[#f0f0f0] dark:bg-[#1c1c1f] opacity-40" />
                    선택 불가
                  </div>
                </div>

                {/* 선택 좌석 현황 */}
                {selectedSeat ? (
                  <div className={`flex items-center justify-between px-3 py-2 ${SECTION_META[selectedSection].idleBg} border ${SECTION_META[selectedSection].idleClass}`}>
                    <div className="flex items-center gap-2">
                      <span className={`text-[10px] font-bold px-1.5 py-0.5 border ${SECTION_META[selectedSection].textClass} border-current`}>
                        {selectedSeat.grade}
                      </span>
                      <span className="text-xs font-semibold text-[#0a0a0a] dark:text-white">
                        {SECTION_META[selectedSection].label} {selectedSeat.row}행 {selectedSeat.number}번
                      </span>
                    </div>
                    <span className={`text-sm font-black ${SECTION_META[selectedSection].textClass}`}>
                      {selectedSeat.price.toLocaleString()}원
                    </span>
                  </div>
                ) : (
                  <p className="text-xs text-center text-[#c8c8c8] dark:text-[#3a3a3e]">
                    좌석을 선택해주세요 · 1매
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ---- OrderSidebar ----
function OrderSidebar({ concert, section, seat }: {
  concert: Concert;
  section: SectionId | null;
  seat: Seat | null;
}) {
  const meta = section ? SECTION_META[section] : null;
  return (
    <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-5 space-y-5">
      <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em]">주문 요약</p>

      <div className="space-y-1.5">
        <p className="font-bold text-[#0a0a0a] dark:text-white text-sm">{concert.title}</p>
        <p className="text-xs text-[#8e8e93]">{concert.artist}</p>
        <p className="text-xs text-[#8e8e93]">{formatDate(concert.concertDate)}</p>
        <p className="text-xs text-[#8e8e93]">{concert.venue}</p>
      </div>

      <div className="border-t border-[#e0e0e0] dark:border-[#2a2a2e]" />

      {seat && meta ? (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <span className={`text-[10px] font-bold px-2 py-0.5 border ${meta.textClass} border-current`}>
              {seat.grade}
            </span>
            <span className="text-sm font-semibold text-[#0a0a0a] dark:text-white">
              {meta.label} {seat.row}행 {seat.number}번
            </span>
          </div>
          <div className="pt-2 border-t border-[#e0e0e0] dark:border-[#2a2a2e] space-y-2">
            <div className="flex justify-between text-xs text-[#8e8e93]">
              <span>티켓 금액</span>
              <span>{seat.price.toLocaleString()}원</span>
            </div>
            <div className="flex justify-between text-xs text-[#8e8e93]">
              <span>예매 수수료</span>
              <span>없음</span>
            </div>
            <div className="flex justify-between text-sm font-black text-[#0a0a0a] dark:text-white pt-2 border-t border-[#e0e0e0] dark:border-[#2a2a2e]">
              <span>합계</span>
              <span className="text-[#e8003d] dark:text-[#ff2d55]">{seat.price.toLocaleString()}원</span>
            </div>
          </div>
        </div>
      ) : (
        <div className="py-4 text-center">
          <p className="text-xs text-[#c8c8c8] dark:text-[#3a3a3e]">좌석을 선택해주세요</p>
        </div>
      )}
    </div>
  );
}

// ---- OrderConfirmStep ----
function OrderConfirmStep({ concert, section, seat, onNext }: {
  concert: Concert;
  section: SectionId;
  seat: Seat;
  onNext: () => void;
}) {
  const [agreed, setAgreed] = useState(false);
  const meta = SECTION_META[section];

  return (
    <div className="space-y-5">
      <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em]">주문 확인</p>

      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e]">
        <div className="px-5 py-3 border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-[#f7f7f7] dark:bg-[#141416]">
          <p className="text-xs font-bold text-[#0a0a0a] dark:text-white">예매 티켓 정보</p>
        </div>
        <div className="p-5 space-y-3">
          {[
            { label: '공연명', value: concert.title },
            { label: '아티스트', value: concert.artist },
            { label: '공연일시', value: `${formatDate(concert.concertDate)} ${formatTime(concert.concertDate)}` },
            { label: '공연장소', value: concert.venue },
            { label: '좌석', value: `${meta.label} ${seat.row}행 ${seat.number}번 (${seat.grade})` },
            { label: '수량', value: '1매' },
          ].map(({ label, value }) => (
            <div key={label} className="flex gap-4 text-sm">
              <span className="text-[#8e8e93] w-20 shrink-0">{label}</span>
              <span className="text-[#0a0a0a] dark:text-white font-medium">{value}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e]">
        <div className="px-5 py-3 border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-[#f7f7f7] dark:bg-[#141416]">
          <p className="text-xs font-bold text-[#0a0a0a] dark:text-white">결제 금액</p>
        </div>
        <div className="p-5 space-y-3">
          <div className="flex justify-between text-sm">
            <span className="text-[#8e8e93]">티켓 금액</span>
            <span className="text-[#0a0a0a] dark:text-white">{seat.price.toLocaleString()}원</span>
          </div>
          <div className="flex justify-between text-sm">
            <span className="text-[#8e8e93]">예매 수수료</span>
            <span className="text-[#0a0a0a] dark:text-white">0원</span>
          </div>
          <div className="flex justify-between text-sm">
            <span className="text-[#8e8e93]">배송비</span>
            <span className="text-[#0a0a0a] dark:text-white">0원</span>
          </div>
          <div className="flex justify-between font-black text-base pt-3 border-t border-[#e0e0e0] dark:border-[#2a2a2e]">
            <span className="text-[#0a0a0a] dark:text-white">총 결제금액</span>
            <span className="text-[#e8003d] dark:text-[#ff2d55] text-xl">{seat.price.toLocaleString()}원</span>
          </div>
        </div>
      </div>

      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e]">
        <div className="px-5 py-3 border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-[#f7f7f7] dark:bg-[#141416]">
          <p className="text-xs font-bold text-[#0a0a0a] dark:text-white">취소 / 환불 규정</p>
        </div>
        <div className="p-5 space-y-1.5 text-xs text-[#8e8e93]">
          <p>· 관람일 7일 전까지 취소 시 취소 수수료 없음</p>
          <p>· 관람일 3~6일 전 취소 시 티켓 금액의 10% 취소 수수료</p>
          <p>· 관람일 1~2일 전 취소 시 티켓 금액의 20% 취소 수수료</p>
          <p>· 관람 당일 취소 불가</p>
          <p className="text-[#c8c8c8] dark:text-[#3a3a3e] mt-2">※ 학습용 프로젝트 — 실제 취소 처리 없음</p>
        </div>
      </div>

      <label className="flex items-start gap-3 cursor-pointer">
        <input
          type="checkbox"
          checked={agreed}
          onChange={e => setAgreed(e.target.checked)}
          className="mt-0.5 accent-[#e8003d]"
        />
        <span className="text-sm text-[#0a0a0a] dark:text-white">
          취소/환불 규정을 확인하였으며, 예매 진행에 동의합니다.
        </span>
      </label>

      <button
        onClick={onNext}
        disabled={!agreed}
        className="w-full py-4 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-40 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
      >
        결제 진행 →
      </button>
    </div>
  );
}

// ---- PaymentStep ----
function PaymentMethodIcon({ method }: { method: PaymentMethod }) {
  if (method === 'card') {
    return (
      <div className="w-9 h-6 border-2 border-current rounded-sm flex flex-col justify-between p-0.5">
        <div className="h-1 bg-current rounded-sm" />
        <div className="flex gap-0.5">
          <div className="h-0.5 bg-current rounded flex-1" />
          <div className="h-0.5 bg-current rounded flex-1" />
        </div>
      </div>
    );
  }
  if (method === 'bank') return <span className="text-xl font-black leading-none">₩</span>;
  if (method === 'kakao') {
    return (
      <div className="w-8 h-8 bg-yellow-400 rounded-lg flex items-center justify-center">
        <span className="text-black font-black text-sm">K</span>
      </div>
    );
  }
  return (
    <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center">
      <span className="text-white font-black text-sm">T</span>
    </div>
  );
}

const PAYMENT_METHODS: { id: PaymentMethod; label: string; desc: string }[] = [
  { id: 'card',  label: '신용/체크카드', desc: 'VISA, MasterCard, 국내 주요카드' },
  { id: 'bank',  label: '계좌이체',      desc: '실시간 계좌이체' },
  { id: 'kakao', label: '카카오페이',    desc: '간편 결제' },
  { id: 'toss',  label: '토스페이',      desc: '간편 결제' },
];

const inputCls = 'w-full border border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-3 py-2.5 text-sm text-[#0a0a0a] dark:text-white placeholder:text-[#c8c8c8] dark:placeholder:text-[#3a3a3e] focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors';

function PaymentStep({ seat, paymentMethod, onSelectMethod, onConfirm, loading, error }: {
  seat: Seat;
  paymentMethod: PaymentMethod | null;
  onSelectMethod: (m: PaymentMethod) => void;
  onConfirm: () => void;
  loading: boolean;
  error: string | null;
}) {
  const [agreed, setAgreed] = useState(false);
  return (
    <div className="space-y-5">
      <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em]">결제 수단 선택</p>

      <div className="grid grid-cols-2 gap-2.5">
        {PAYMENT_METHODS.map(({ id, label, desc }) => (
          <button
            key={id}
            onClick={() => onSelectMethod(id)}
            className={`border p-4 text-left flex items-center gap-3 transition-all duration-150 ${
              paymentMethod === id
                ? 'border-[#e8003d] dark:border-[#ff2d55] bg-[#e8003d]/5 dark:bg-[#ff2d55]/10'
                : 'border-[#e0e0e0] dark:border-[#2a2a2e] hover:border-[#8e8e93] dark:hover:border-[#5a5a5e]'
            }`}
          >
            <div className={`shrink-0 ${paymentMethod === id ? 'text-[#e8003d] dark:text-[#ff2d55]' : 'text-[#8e8e93]'}`}>
              <PaymentMethodIcon method={id} />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-[#0a0a0a] dark:text-white">{label}</p>
              <p className="text-[11px] text-[#8e8e93]">{desc}</p>
            </div>
            {paymentMethod === id && (
              <div className="ml-auto w-4 h-4 bg-[#e8003d] dark:bg-[#ff2d55] flex items-center justify-center shrink-0">
                <svg className="w-2.5 h-2.5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                </svg>
              </div>
            )}
          </button>
        ))}
      </div>

      {/* 카드 정보 입력 폼 (신용/체크카드 선택 시) */}
      {paymentMethod === 'card' && (
        <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-5 space-y-4" style={{ animation: 'stepEnter 0.18s ease-out' }}>
          <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em]">카드 정보</p>
          <div>
            <label className="text-xs text-[#8e8e93] mb-1.5 block">카드 번호</label>
            <input
              type="text"
              placeholder="0000  —  0000  —  0000  —  0000"
              maxLength={19}
              className={inputCls}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-[#8e8e93] mb-1.5 block">유효 기간</label>
              <input type="text" placeholder="MM / YY" maxLength={7} className={inputCls} />
            </div>
            <div>
              <label className="text-xs text-[#8e8e93] mb-1.5 block">CVC</label>
              <input type="text" placeholder="000" maxLength={3} className={inputCls} />
            </div>
          </div>
          <div>
            <label className="text-xs text-[#8e8e93] mb-1.5 block">카드 소유자명</label>
            <input type="text" placeholder="홍길동" className={inputCls} />
          </div>
          <p className="text-[10px] text-[#c8c8c8] dark:text-[#3a3a3e]">
            ※ 학습용 프로젝트 — 실제 카드 정보를 입력하지 마세요
          </p>
        </div>
      )}

      <div className="border-l-2 border-blue-400 pl-3 py-1">
        <p className="text-xs text-[#8e8e93]">학습용 프로젝트 — 실제 결제가 발생하지 않습니다.</p>
      </div>

      <label className="flex items-start gap-3 cursor-pointer">
        <input
          type="checkbox"
          checked={agreed}
          onChange={e => setAgreed(e.target.checked)}
          className="mt-0.5 accent-[#e8003d]"
        />
        <span className="text-sm text-[#0a0a0a] dark:text-white">
          개인정보 수집 및 이용에 동의하며, 최종 결제 내용을 확인하였습니다.
        </span>
      </label>

      {error && (
        <div className="border-l-2 border-[#e8003d] pl-3 py-1">
          <p className="text-xs text-[#e8003d] dark:text-[#ff2d55]">{error}</p>
        </div>
      )}

      <button
        onClick={onConfirm}
        disabled={!paymentMethod || !agreed || loading}
        className="w-full py-4 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-40 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
      >
        {loading ? (
          <span className="flex items-center justify-center gap-2">
            <span className="w-4 h-4 rounded-full border-2 border-white/30 border-t-white animate-spin" />
            결제 처리 중...
          </span>
        ) : (
          `${seat.price.toLocaleString()}원 결제하기`
        )}
      </button>
    </div>
  );
}

// ---- CompleteStep ----
function CompleteStep({ concert, section, seat, bookingId, onViewBookings, onGoHome }: {
  concert: Concert;
  section: SectionId;
  seat: Seat;
  bookingId: number;
  onViewBookings: () => void;
  onGoHome: () => void;
}) {
  const meta = SECTION_META[section];
  return (
    <div className="max-w-lg mx-auto space-y-8 py-4">
      <div className="text-center space-y-3">
        <div className="inline-flex items-center justify-center w-16 h-16 bg-green-500/10 dark:bg-green-500/20">
          <svg className="w-8 h-8 text-green-500 dark:text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M5 13l4 4L19 7" />
          </svg>
        </div>
        <div>
          <h2 className="text-2xl font-black text-[#0a0a0a] dark:text-white">예매 완료</h2>
          <p className="text-sm text-[#8e8e93] mt-1">티켓이 성공적으로 예매되었습니다</p>
        </div>
      </div>

      {/* Ticket card */}
      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] overflow-hidden">
        <div className="bg-[#e8003d] dark:bg-[#c20033] px-6 py-4">
          <p className="text-white/70 text-xs font-semibold tracking-wider uppercase mb-0.5">{concert.artist}</p>
          <p className="text-white font-black text-lg leading-tight">{concert.title}</p>
        </div>

        <div className="bg-white dark:bg-[#141416] px-6 py-5 space-y-4">
          <div className="grid grid-cols-2 gap-x-6 gap-y-4">
            {[
              { label: '공연일시', value: `${new Date(concert.concertDate).toLocaleDateString('ko-KR', { month: 'long', day: 'numeric' })}\n${formatTime(concert.concertDate)}` },
              { label: '공연장소', value: concert.venue },
              { label: '좌석',     value: `${meta.label} ${seat.row}행 ${seat.number}번` },
              { label: '등급',     value: seat.grade },
            ].map(({ label, value }) => (
              <div key={label}>
                <p className="text-[9px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-1">{label}</p>
                <p className="text-sm font-semibold text-[#0a0a0a] dark:text-white whitespace-pre-line">{value}</p>
              </div>
            ))}
          </div>

          {/* Tear line */}
          <div className="relative border-t border-dashed border-[#d0d0d0] dark:border-[#2a2a2e] my-1">
            <div className="absolute -left-6 -top-2.5 w-5 h-5 rounded-full bg-[#f7f7f7] dark:bg-[#0a0a0b] border border-[#e0e0e0] dark:border-[#2a2a2e]" />
            <div className="absolute -right-6 -top-2.5 w-5 h-5 rounded-full bg-[#f7f7f7] dark:bg-[#0a0a0b] border border-[#e0e0e0] dark:border-[#2a2a2e]" />
          </div>

          {/* Booking number + QR code */}
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-[9px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">예매 번호</p>
              <p className="font-mono text-2xl font-black text-[#e8003d] dark:text-[#ff2d55]">
                #{String(bookingId).padStart(6, '0')}
              </p>
            </div>
            {/* QR code placeholder */}
              <div aria-label="QR 예시 — 입장용 QR이 아닙니다" className="w-24 h-24 p-1.5 bg-white border border-[#d0d0d0] shrink-0">
              <div
                className="w-full h-full grid gap-0"
                style={{ gridTemplateColumns: 'repeat(17, 1fr)' }}
              >
                {QR_GRID.flat().map((bit, i) => (
                  <div key={i} className={bit ? 'bg-[#0a0a0a]' : 'bg-white'} />
                ))}
              </div>
                <span className="text-[9px] text-[#8e8e93]">입장용 QR이 아닙니다</span>
            </div>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        <button
          onClick={onViewBookings}
          className="w-full py-4 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] active:scale-[0.98] transition-all"
        >
          예매 내역 보기
        </button>
        <button
          onClick={onGoHome}
          className="w-full py-3 border border-[#e0e0e0] dark:border-[#2a2a2e] text-sm font-semibold text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white hover:border-[#8e8e93] dark:hover:border-[#5a5a5e] transition-all"
        >
          콘서트 목록으로
        </button>
      </div>
    </div>
  );
}

// ---- BookingRoom (main) ----
export default function BookingRoom() {
  const { concertId } = useParams<{ concertId: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const id = Number(concertId);

  const queueToken = (location.state as { queueToken?: string | null })?.queueToken ?? null;

  const [step, setStep] = useState<Step>('DATE_SELECT');
  const [concert, setConcert] = useState<Concert | null>(null);
  const [loading, setLoading] = useState(true);

  const [selectedSection, setSelectedSection] = useState<SectionId | null>(null);
  const [seats, setSeats] = useState<Seat[]>([]);
  const [loadingSeats, setLoadingSeats] = useState(false);
  const [seatError, setSeatError] = useState<string | null>(null);
  const [selectedSeat, setSelectedSeat] = useState<Seat | null>(null);

  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod | null>(null);
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [paymentError, setPaymentError] = useState<string | null>(null);

  const [bookingId, setBookingId] = useState<number | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getConcertById(id)
      .then(setConcert)
      .catch(() => setConcert(null))
      .finally(() => setLoading(false));
  }, [id]);

  const handleSelectSection = async (sectionId: SectionId) => {
    setSelectedSection(sectionId);
    setSelectedSeat(null);
    setSeatError(null);
    setLoadingSeats(true);
    try {
      const data = await getSeats(id);
      setSeats(data.filter(s => s.section === sectionId));
    } catch {
      setSeatError('좌석 정보를 불러오지 못했습니다.');
      setSeats([]);
    } finally {
      setLoadingSeats(false);
    }
  };

  const handlePayment = async () => {
    if (!concert || !selectedSeat) return;
    setPaymentError(null);
    setPaymentLoading(true);
    try {
      const booking = await createBooking(
        { concertId: concert.id, seatId: selectedSeat.id },
        queueToken ?? undefined
      );
      setBookingId(booking.id);
      setStep('COMPLETE');
    } catch {
      setPaymentError('예매 요청에 실패했습니다. 좌석 상태를 확인하고 다시 시도해주세요.');
    } finally {
      setPaymentLoading(false);
    }
  };

  const handleBack = () => {
    const idx = STEP_ORDER.indexOf(step);
    if (idx > 0) setStep(STEP_ORDER[idx - 1]);
  };

  if (loading) {
    return (
      <div className="min-h-[calc(100vh-3.5rem)] flex items-center justify-center">
        <div className="relative w-12 h-12">
          <div className="absolute inset-0 rounded-full border-4 border-[#e0e0e0] dark:border-[#2a2a2e]" />
          <div className="absolute inset-0 rounded-full border-4 border-t-[#e8003d] dark:border-t-[#ff2d55] animate-spin" />
        </div>
      </div>
    );
  }

  if (!concert) {
    return (
      <div className="min-h-[calc(100vh-3.5rem)] flex flex-col items-center justify-center gap-4">
        <p className="text-[#8e8e93]">콘서트 정보를 불러오지 못했습니다</p>
        <button
          onClick={() => navigate('/')}
          className="text-[#e8003d] dark:text-[#ff2d55] text-sm hover:underline"
        >
          목록으로 돌아가기
        </button>
      </div>
    );
  }

  const showSidebar = !['DATE_SELECT', 'COMPLETE'].includes(step);
  const canGoBack = step !== 'DATE_SELECT' && step !== 'COMPLETE';

  const renderContent = () => {
    switch (step) {
      case 'DATE_SELECT':
        return <DateSelectStep concert={concert} onNext={() => setStep('SEAT_SELECT')} />;

      case 'SEAT_SELECT':
        return (
          <>
            <SeatSelectStep
              concert={concert}
              selectedSection={selectedSection}
              seats={seats}
              loadingSeats={loadingSeats}
              seatError={seatError}
              selectedSeat={selectedSeat}
              onSelectSection={handleSelectSection}
              onSelectSeat={setSelectedSeat}
            />
            <button
              onClick={() => setStep('ORDER_CONFIRM')}
              disabled={!selectedSeat}
              className="w-full mt-5 py-4 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-40 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
            >
              {selectedSeat ? '선택 완료 → 주문 확인' : '좌석을 선택해주세요'}
            </button>
          </>
        );

      case 'ORDER_CONFIRM':
        return selectedSeat && selectedSection ? (
          <OrderConfirmStep
            concert={concert}
            section={selectedSection}
            seat={selectedSeat}
            onNext={() => setStep('PAYMENT')}
          />
        ) : null;

      case 'PAYMENT':
        return selectedSeat ? (
          <PaymentStep
            seat={selectedSeat}
            paymentMethod={paymentMethod}
            onSelectMethod={setPaymentMethod}
            onConfirm={handlePayment}
            loading={paymentLoading}
            error={paymentError}
          />
        ) : null;

      case 'COMPLETE':
        return bookingId !== null && selectedSeat && selectedSection ? (
          <CompleteStep
            concert={concert}
            section={selectedSection}
            seat={selectedSeat}
            bookingId={bookingId}
            onViewBookings={() => navigate('/bookings')}
            onGoHome={() => navigate('/')}
          />
        ) : null;
    }
  };

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-white dark:bg-[#0a0a0b]">
      <ConcertInfoBar concert={concert} />
      <StepProgressBar step={step} />

      <div className="mx-auto max-w-5xl px-4 sm:px-6 py-8">
        {/* 이전 단계 버튼 */}
        {canGoBack && (
          <button
            onClick={handleBack}
            className="flex items-center gap-1.5 text-xs text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors group mb-6"
          >
            <svg className="w-3.5 h-3.5 group-hover:-translate-x-0.5 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
            이전 단계
          </button>
        )}

        {/* Step content with entrance animation */}
        {showSidebar ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div
              key={step}
              className="md:col-span-2"
              style={{ animation: 'stepEnter 0.18s ease-out' }}
            >
              {renderContent()}
            </div>
            <div>
              <OrderSidebar concert={concert} section={selectedSection} seat={selectedSeat} />
            </div>
          </div>
        ) : (
          <div key={step} style={{ animation: 'stepEnter 0.18s ease-out' }}>
            {renderContent()}
          </div>
        )}
      </div>
    </div>
  );
}
