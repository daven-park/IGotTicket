import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getConcertById, getSeats, createConcert, updateConcert, ConcertFormData } from '../api/concert';
import { Concert, SeatGrade, SeatPlan } from '../types/concert';

// ────────────────────────────────────────────────────────────
// 상수
// ────────────────────────────────────────────────────────────
const STATUS_OPTIONS: Array<Exclude<Concert['status'], 'SOLD_OUT'>> = ['AVAILABLE', 'ENDED'];
const STATUS_LABEL: Record<Concert['status'], string> = {
  AVAILABLE: '예매 가능',
  SOLD_OUT: '매진',
  ENDED: '종료',
};

const GRADE_OPTIONS: SeatGrade[] = ['VIP', 'R', 'S', 'A'];
const GRADE_COLOR: Record<SeatGrade, string> = {
  VIP: 'text-amber-400',
  R: 'text-rose-400',
  S: 'text-blue-400',
  A: 'text-emerald-400',
};

const DEFAULT_SEAT_PLAN: SeatPlan = {
  section: '',
  grade: 'VIP',
  price: 0,
  seatCount: 100,
  seatsPerRow: 10,
};

// ────────────────────────────────────────────────────────────
// 기본 폼 상태 (seatPlans 제외)
// ────────────────────────────────────────────────────────────
interface BaseForm {
  title: string;
  artist: string;
  venue: string;
  concertDate: string;
  price: number;
  imageUrl: string;
  status: Concert['status'];
}

const EMPTY_FORM: BaseForm = {
  title: '',
  artist: '',
  venue: '',
  concertDate: '',
  price: 0,
  imageUrl: '',
  status: 'AVAILABLE',
};

// ────────────────────────────────────────────────────────────
// 서브 컴포넌트
// ────────────────────────────────────────────────────────────
function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <label className="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-1.5">
        {label}
      </label>
      {children}
      {error && <p className="mt-1 text-xs text-red-400">{error}</p>}
    </div>
  );
}

function inputCls(hasError?: boolean) {
  return `w-full bg-zinc-800 border ${
    hasError ? 'border-red-500' : 'border-zinc-700'
  } rounded-xl px-4 py-2.5 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30 transition-colors`;
}

function selectCls() {
  return 'w-full bg-zinc-800 border border-zinc-700 rounded-xl px-3 py-2.5 text-sm text-white focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30 transition-colors';
}

function seatRowSummary(seatPlan: SeatPlan): string {
  if (seatPlan.seatCount < 1 || seatPlan.seatsPerRow < 1) return '—';

  const fullRows = Math.floor(seatPlan.seatCount / seatPlan.seatsPerRow);
  const remainingSeats = seatPlan.seatCount % seatPlan.seatsPerRow;
  if (remainingSeats === 0) return `${fullRows}행 × ${seatPlan.seatsPerRow}석`;
  if (fullRows === 0) return `1행 × ${remainingSeats}석`;
  return `${fullRows}행 × ${seatPlan.seatsPerRow}석 + 마지막 1행 ${remainingSeats}석`;
}

// ────────────────────────────────────────────────────────────
// 기존 시트 데이터 → SeatPlan 배열로 변환 (수정 모드 로드 시)
// ────────────────────────────────────────────────────────────
function buildSeatPlansFromSeats(seats: Awaited<ReturnType<typeof getSeats>>): SeatPlan[] {
  const map = new Map<
    string,
    { section: string; grade: SeatGrade; price: number; rows: Map<string, number> }
  >();

  for (const seat of seats) {
    const key = `${seat.section}__${seat.grade}`;
    if (!map.has(key)) {
      map.set(key, {
        section: seat.section,
        grade: seat.grade as SeatGrade,
        price: seat.price,
        rows: new Map(),
      });
    }
    const entry = map.get(key)!;
    entry.rows.set(seat.row, (entry.rows.get(seat.row) ?? 0) + 1);
  }

  return Array.from(map.values()).map((entry) => {
    const rowCounts = Array.from(entry.rows.values());
    const seatsPerRow = rowCounts.length > 0 ? rowCounts[0] : 10;
    const seatCount = rowCounts.reduce((s, c) => s + c, 0);
    return { section: entry.section, grade: entry.grade, price: entry.price, seatCount, seatsPerRow };
  });
}

// ────────────────────────────────────────────────────────────
// 메인 컴포넌트
// ────────────────────────────────────────────────────────────
export default function ConcertForm() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  const [form, setForm] = useState<BaseForm>(EMPTY_FORM);
  const [seatPlans, setSeatPlans] = useState<SeatPlan[]>([{ ...DEFAULT_SEAT_PLAN }]);

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(isEdit);
  const [submitting, setSubmitting] = useState(false);
  const [fetchError, setFetchError] = useState<string | null>(null);

  // 총 좌석 수 자동 계산
  const totalSeats = seatPlans.reduce((sum, sp) => sum + sp.seatCount, 0);

  // ── 수정 모드: 기존 데이터 로드 ──────────────────────────
  useEffect(() => {
    if (!isEdit) return;
    (async () => {
      try {
        const [concert, seats] = await Promise.all([
          getConcertById(Number(id)),
          getSeats(Number(id)),
        ]);

        const dt = concert.concertDate.slice(0, 16);
        setForm({
          title: concert.title,
          artist: concert.artist,
          venue: concert.venue,
          concertDate: dt,
          price: concert.price,
          imageUrl: concert.imageUrl ?? '',
          status: concert.status,
        });

        const plans = buildSeatPlansFromSeats(seats);
        setSeatPlans(plans.length > 0 ? plans : [{ ...DEFAULT_SEAT_PLAN }]);
      } catch {
        setFetchError('콘서트 정보를 불러오는데 실패했습니다.');
      } finally {
        setLoading(false);
      }
    })();
  }, [id, isEdit]);

  // ── 폼 필드 업데이트 ────────────────────────────────────
  const setField = (key: keyof BaseForm, value: string | number) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  // ── 좌석 플랜 CRUD ──────────────────────────────────────
  const addSeatPlan = () =>
    setSeatPlans((prev) => [...prev, { ...DEFAULT_SEAT_PLAN }]);

  const removeSeatPlan = (idx: number) =>
    setSeatPlans((prev) => prev.filter((_, i) => i !== idx));

  const updateSeatPlan = (idx: number, key: keyof SeatPlan, value: string | number) =>
    setSeatPlans((prev) =>
      prev.map((sp, i) => (i === idx ? { ...sp, [key]: value } : sp))
    );

  // ── 유효성 검사 ─────────────────────────────────────────
  const validate = (): boolean => {
    const e: Record<string, string> = {};

    if (!form.title.trim()) e.title = '공연명을 입력하세요.';
    if (!form.artist.trim()) e.artist = '아티스트를 입력하세요.';
    if (!form.venue.trim()) e.venue = '장소를 입력하세요.';
    if (!form.concertDate) e.concertDate = '공연 일시를 선택하세요.';
    if (!Number.isInteger(form.price) || form.price < 0) {
      e.price = '가격은 0 이상의 정수여야 합니다.';
    }

    if (seatPlans.length === 0) {
      e.seatPlans = '좌석 구성을 최소 1개 이상 추가하세요.';
    } else {
      seatPlans.forEach((sp, i) => {
        if (!sp.section.trim()) e[`sp_section_${i}`] = '구역명을 입력하세요.';
        if (!Number.isInteger(sp.seatCount) || sp.seatCount < 1) {
          e[`sp_seatCount_${i}`] = '좌석 수는 1 이상의 정수여야 합니다.';
        }
        if (!Number.isInteger(sp.seatsPerRow) || sp.seatsPerRow < 1) {
          e[`sp_seatsPerRow_${i}`] = '행당 좌석 수는 1 이상의 정수여야 합니다.';
        }
        if (!Number.isInteger(sp.price) || sp.price < 0) {
          e[`sp_price_${i}`] = '가격은 0 이상의 정수여야 합니다.';
        }
      });

      const normalizedSections = seatPlans
        .map((sp) => sp.section.trim().toUpperCase())
        .filter((section) => section.length > 0);
      if (normalizedSections.length !== new Set(normalizedSections).size) {
        e.seatPlans = '구역명이 중복되었습니다. 각 구역명은 고유해야 합니다.';
      }
    }

    setErrors(e);
    return Object.keys(e).length === 0;
  };

  // ── 제출 ────────────────────────────────────────────────
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;
    setSubmitting(true);

    try {
      const concertDate =
        form.concertDate.length === 16 ? form.concertDate + ':00' : form.concertDate;

      const payload: ConcertFormData = {
        title: form.title.trim(),
        artist: form.artist.trim(),
        venue: form.venue.trim(),
        concertDate,
        price: form.price,
        imageUrl: form.imageUrl.trim() || undefined,
        status: form.status,
        seatPlans: seatPlans.map((seatPlan) => ({
          ...seatPlan,
          section: seatPlan.section.trim().toUpperCase(),
        })),
      };

      if (isEdit) {
        await updateConcert(Number(id), payload);
      } else {
        await createConcert(payload);
      }
      navigate('/');
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data?.message ??
        '저장에 실패했습니다. 다시 시도해주세요.';
      setErrors((prev) => ({ ...prev, _submit: msg }));
    } finally {
      setSubmitting(false);
    }
  };

  // ── 로딩 / 에러 상태 ────────────────────────────────────
  if (loading) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 animate-pulse space-y-4">
        <div className="h-8 bg-zinc-800 rounded w-1/3" />
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="h-12 bg-zinc-800 rounded-xl" />
        ))}
      </div>
    );
  }

  if (fetchError) {
    return (
      <div className="flex flex-col items-center justify-center py-32 text-center">
        <p className="text-lg text-zinc-400">{fetchError}</p>
        <button onClick={() => navigate('/admin')} className="mt-4 text-amber-400 text-sm">
          관리자로 돌아가기
        </button>
      </div>
    );
  }

  // ── 렌더 ────────────────────────────────────────────────
  return (
    <div className="mx-auto max-w-2xl px-4 sm:px-6 py-10">
      {/* 헤더 */}
      <div className="mb-8">
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-2 text-sm text-zinc-500 hover:text-white mb-6 transition-colors group"
        >
          <svg
            className="w-4 h-4 group-hover:-translate-x-1 transition-transform"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          뒤로
        </button>
        <div className="flex items-center gap-3 mb-1">
          <span className="px-2 py-0.5 rounded-md bg-amber-500/20 text-amber-400 text-xs font-bold tracking-widest uppercase">
            Admin
          </span>
          <h1 className="font-display text-3xl font-bold text-white">
            {isEdit ? '콘서트 수정' : '콘서트 등록'}
          </h1>
        </div>
        <p className="text-zinc-500 text-sm">
          {isEdit ? '콘서트 정보를 수정합니다.' : '새 콘서트를 등록합니다.'}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* ── 공연 기본 정보 ── */}
        <Field label="공연명 *" error={errors.title}>
          <input
            type="text"
            value={form.title}
            onChange={(e) => setField('title', e.target.value)}
            placeholder="아이유 콘서트 HEREH"
            maxLength={200}
            className={inputCls(!!errors.title)}
          />
        </Field>

        <Field label="아티스트 *" error={errors.artist}>
          <input
            type="text"
            value={form.artist}
            onChange={(e) => setField('artist', e.target.value)}
            placeholder="아이유 (IU)"
            maxLength={100}
            className={inputCls(!!errors.artist)}
          />
        </Field>

        <Field label="장소 *" error={errors.venue}>
          <input
            type="text"
            value={form.venue}
            onChange={(e) => setField('venue', e.target.value)}
            placeholder="서울 올림픽주경기장"
            maxLength={200}
            className={inputCls(!!errors.venue)}
          />
        </Field>

        <Field label="공연 일시 *" error={errors.concertDate}>
          <input
            type="datetime-local"
            value={form.concertDate}
            onChange={(e) => setField('concertDate', e.target.value)}
            className={inputCls(!!errors.concertDate) + ' [color-scheme:dark]'}
          />
        </Field>

        <Field label="대표 가격 (원) *" error={errors.price}>
          <input
            type="number"
            value={form.price}
            onChange={(e) => setField('price', Number(e.target.value))}
            min={0}
            step={1000}
            className={inputCls(!!errors.price)}
          />
          <p className="mt-1 text-xs text-zinc-600">콘서트 카드에 표시될 대표 가격 (VIP 기준 권장)</p>
        </Field>

        <Field label="이미지 URL (선택)">
          <input
            type="url"
            value={form.imageUrl}
            onChange={(e) => setField('imageUrl', e.target.value)}
            placeholder="https://..."
            maxLength={500}
            className={inputCls()}
          />
        </Field>

        <Field label="상태 *">
          {form.status === 'SOLD_OUT' ? (
            <div className="rounded-xl border border-zinc-700 bg-zinc-800 px-4 py-2.5 text-sm font-bold text-zinc-300">
              {STATUS_LABEL.SOLD_OUT}
            </div>
          ) : (
            <div className="flex gap-3">
              {STATUS_OPTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setField('status', s)}
                  className={`flex-1 py-2.5 rounded-xl text-sm font-bold border transition-all ${
                    form.status === s
                      ? 'bg-amber-500 border-amber-500 text-black'
                      : 'bg-zinc-800 border-zinc-700 text-zinc-400 hover:border-zinc-500'
                  }`}
                >
                  {STATUS_LABEL[s]}
                </button>
              ))}
            </div>
          )}
          <p className="mt-1 text-xs text-zinc-600">
            매진 상태는 잔여 좌석이 0이 될 때 서버에서 자동으로 설정됩니다.
          </p>
        </Field>

        {/* ── 좌석 구성 ── */}
        <div className="pt-2">
          <div className="flex items-center justify-between mb-3">
            <label className="text-xs font-bold text-zinc-400 uppercase tracking-widest">
              좌석 구성 *
            </label>
            <button
              type="button"
              onClick={addSeatPlan}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-800 border border-zinc-700 text-xs text-amber-400 font-bold hover:border-amber-500 transition-all"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
              </svg>
              구역 추가
            </button>
          </div>

          {errors.seatPlans && (
            <p className="mb-2 text-xs text-red-400">{errors.seatPlans}</p>
          )}

          <div className="space-y-3">
            {seatPlans.map((sp, i) => (
              <div
                key={i}
                className="bg-zinc-900 border border-zinc-700 rounded-2xl p-4 space-y-3"
              >
                {/* 구역명 + 등급 */}
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs text-zinc-500 mb-1">구역명</label>
                    <input
                      type="text"
                      value={sp.section}
                      onChange={(e) => updateSeatPlan(i, 'section', e.target.value)}
                      placeholder="A구역"
                      maxLength={10}
                      className={inputCls(!!errors[`sp_section_${i}`])}
                    />
                    {errors[`sp_section_${i}`] && (
                      <p className="mt-0.5 text-xs text-red-400">{errors[`sp_section_${i}`]}</p>
                    )}
                  </div>
                  <div>
                    <label className="block text-xs text-zinc-500 mb-1">등급</label>
                    <select
                      value={sp.grade}
                      onChange={(e) => updateSeatPlan(i, 'grade', e.target.value as SeatGrade)}
                      className={selectCls()}
                    >
                      {GRADE_OPTIONS.map((g) => (
                        <option key={g} value={g}>
                          {g}
                        </option>
                      ))}
                    </select>
                    <p className={`mt-0.5 text-xs font-bold ${GRADE_COLOR[sp.grade]}`}>{sp.grade}</p>
                  </div>
                </div>

                {/* 가격 + 좌석수 + 행당 좌석수 */}
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label className="block text-xs text-zinc-500 mb-1">가격 (원)</label>
                    <input
                      type="number"
                      value={sp.price}
                      onChange={(e) => updateSeatPlan(i, 'price', Number(e.target.value))}
                      min={0}
                      step={1000}
                      className={inputCls(!!errors[`sp_price_${i}`])}
                    />
                    {errors[`sp_price_${i}`] && (
                      <p className="mt-0.5 text-xs text-red-400">{errors[`sp_price_${i}`]}</p>
                    )}
                  </div>
                  <div>
                    <label className="block text-xs text-zinc-500 mb-1">총 좌석 수</label>
                    <input
                      type="number"
                      value={sp.seatCount}
                      onChange={(e) => updateSeatPlan(i, 'seatCount', Number(e.target.value))}
                      min={1}
                      className={inputCls(!!errors[`sp_seatCount_${i}`])}
                    />
                    {errors[`sp_seatCount_${i}`] && (
                      <p className="mt-0.5 text-xs text-red-400">{errors[`sp_seatCount_${i}`]}</p>
                    )}
                  </div>
                  <div>
                    <label className="block text-xs text-zinc-500 mb-1">행당 좌석 수</label>
                    <input
                      type="number"
                      value={sp.seatsPerRow}
                      onChange={(e) => updateSeatPlan(i, 'seatsPerRow', Number(e.target.value))}
                      min={1}
                      className={inputCls(!!errors[`sp_seatsPerRow_${i}`])}
                    />
                    {errors[`sp_seatsPerRow_${i}`] && (
                      <p className="mt-0.5 text-xs text-red-400">{errors[`sp_seatsPerRow_${i}`]}</p>
                    )}
                  </div>
                </div>

                {/* 행 수 미리보기 + 삭제 */}
                <div className="flex items-center justify-between pt-1">
                  <p className="text-xs text-zinc-600">
                    {seatRowSummary(sp)}
                  </p>
                  {seatPlans.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeSeatPlan(i)}
                      className="text-xs text-zinc-600 hover:text-red-400 transition-colors"
                    >
                      구역 삭제
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* 총 좌석 합계 */}
          <div className="mt-3 flex items-center justify-between px-1">
            <span className="text-xs text-zinc-500">총 좌석 (자동 계산)</span>
            <span className="text-sm font-bold text-white">{totalSeats.toLocaleString()}석</span>
          </div>
          <p className="mt-1 px-1 text-xs text-zinc-600">
            서버가 이 좌석 구성으로 실제 좌석을 생성하고 총 좌석과 잔여 좌석을 계산합니다.
          </p>
        </div>

        {/* ── 제출 에러 ── */}
        {errors._submit && (
          <div className="rounded-xl bg-red-500/10 border border-red-500/20 px-4 py-3">
            <p className="text-sm text-red-400">{errors._submit}</p>
          </div>
        )}

        {/* ── 버튼 ── */}
        <div className="flex gap-3 pt-2">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="flex-1 py-3 rounded-xl border border-zinc-700 text-zinc-400 text-sm font-bold hover:border-zinc-500 hover:text-white transition-all"
          >
            취소
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="flex-1 py-3 rounded-xl bg-amber-500 text-black text-sm font-bold hover:bg-amber-400 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
          >
            {submitting ? '저장 중...' : isEdit ? '수정 완료' : '등록'}
          </button>
        </div>
      </form>
    </div>
  );
}
