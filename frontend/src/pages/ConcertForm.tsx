import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getConcertById, createConcert, updateConcert, ConcertFormData } from '../api/concert';
import { Concert } from '../types/concert';

const STATUS_OPTIONS: Concert['status'][] = ['AVAILABLE', 'SOLD_OUT', 'ENDED'];
const STATUS_LABEL: Record<Concert['status'], string> = {
  AVAILABLE: '예매 가능',
  SOLD_OUT: '매진',
  ENDED: '종료',
};

const EMPTY_FORM: ConcertFormData = {
  title: '',
  artist: '',
  venue: '',
  concertDate: '',
  totalSeats: 0,
  availableSeats: 0,
  price: 0,
  imageUrl: '',
  status: 'AVAILABLE',
};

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

export default function ConcertForm() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  const [form, setForm] = useState<ConcertFormData>(EMPTY_FORM);
  const [errors, setErrors] = useState<Partial<Record<keyof ConcertFormData, string>>>({});
  const [loading, setLoading] = useState(isEdit);
  const [submitting, setSubmitting] = useState(false);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    if (!isEdit) return;
    (async () => {
      try {
        const concert = await getConcertById(Number(id));
        // concertDate: LocalDateTime → datetime-local 형식 "YYYY-MM-DDTHH:mm"
        const dt = concert.concertDate.slice(0, 16);
        setForm({
          title: concert.title,
          artist: concert.artist,
          venue: concert.venue,
          concertDate: dt,
          totalSeats: concert.totalSeats,
          availableSeats: concert.availableSeats,
          price: concert.price,
          imageUrl: concert.imageUrl ?? '',
          status: concert.status,
        });
      } catch {
        setFetchError('콘서트 정보를 불러오는데 실패했습니다.');
      } finally {
        setLoading(false);
      }
    })();
  }, [id, isEdit]);

  const set = (key: keyof ConcertFormData, value: string | number) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  const validate = (): boolean => {
    const e: Partial<Record<keyof ConcertFormData, string>> = {};
    if (!form.title.trim()) e.title = '공연명을 입력하세요.';
    if (!form.artist.trim()) e.artist = '아티스트를 입력하세요.';
    if (!form.venue.trim()) e.venue = '장소를 입력하세요.';
    if (!form.concertDate) e.concertDate = '공연 일시를 선택하세요.';
    if (form.totalSeats < 1) e.totalSeats = '총 좌석 수는 1 이상이어야 합니다.';
    if (form.availableSeats < 0) e.availableSeats = '잔여석은 0 이상이어야 합니다.';
    if (form.availableSeats > form.totalSeats) e.availableSeats = '잔여석은 총 좌석보다 클 수 없습니다.';
    if (form.price < 0) e.price = '가격은 0 이상이어야 합니다.';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;
    setSubmitting(true);
    try {
      const payload: ConcertFormData = {
        ...form,
        // datetime-local → ISO LocalDateTime (초 추가)
        concertDate: form.concertDate.length === 16 ? form.concertDate + ':00' : form.concertDate,
        imageUrl: form.imageUrl?.trim() || undefined,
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
      setErrors((prev) => ({ ...prev, _submit: msg } as typeof prev));
    } finally {
      setSubmitting(false);
    }
  };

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
        <button onClick={() => navigate('/')} className="mt-4 text-amber-400 text-sm">
          목록으로 돌아가기
        </button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-4 sm:px-6 py-10">
      {/* Header */}
      <div className="mb-8">
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-2 text-sm text-zinc-500 hover:text-white mb-6 transition-colors group"
        >
          <svg className="w-4 h-4 group-hover:-translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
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
        {/* 공연명 */}
        <Field label="공연명 *" error={errors.title}>
          <input
            type="text"
            value={form.title}
            onChange={(e) => set('title', e.target.value)}
            placeholder="아이유 콘서트 HEREH"
            maxLength={200}
            className={inputCls(!!errors.title)}
          />
        </Field>

        {/* 아티스트 */}
        <Field label="아티스트 *" error={errors.artist}>
          <input
            type="text"
            value={form.artist}
            onChange={(e) => set('artist', e.target.value)}
            placeholder="아이유 (IU)"
            maxLength={100}
            className={inputCls(!!errors.artist)}
          />
        </Field>

        {/* 장소 */}
        <Field label="장소 *" error={errors.venue}>
          <input
            type="text"
            value={form.venue}
            onChange={(e) => set('venue', e.target.value)}
            placeholder="서울 올림픽주경기장"
            maxLength={200}
            className={inputCls(!!errors.venue)}
          />
        </Field>

        {/* 공연 일시 */}
        <Field label="공연 일시 *" error={errors.concertDate}>
          <input
            type="datetime-local"
            value={form.concertDate}
            onChange={(e) => set('concertDate', e.target.value)}
            className={inputCls(!!errors.concertDate) + ' [color-scheme:dark]'}
          />
        </Field>

        {/* 좌석 */}
        <div className="grid grid-cols-2 gap-4">
          <Field label="총 좌석 수 *" error={errors.totalSeats}>
            <input
              type="number"
              value={form.totalSeats}
              onChange={(e) => set('totalSeats', Number(e.target.value))}
              min={1}
              className={inputCls(!!errors.totalSeats)}
            />
          </Field>
          <Field label="잔여석 *" error={errors.availableSeats}>
            <input
              type="number"
              value={form.availableSeats}
              onChange={(e) => set('availableSeats', Number(e.target.value))}
              min={0}
              className={inputCls(!!errors.availableSeats)}
            />
          </Field>
        </div>

        {/* 가격 */}
        <Field label="기본 가격 (원) *" error={errors.price}>
          <input
            type="number"
            value={form.price}
            onChange={(e) => set('price', Number(e.target.value))}
            min={0}
            step={1000}
            className={inputCls(!!errors.price)}
          />
        </Field>

        {/* 이미지 URL */}
        <Field label="이미지 URL (선택)">
          <input
            type="url"
            value={form.imageUrl}
            onChange={(e) => set('imageUrl', e.target.value)}
            placeholder="https://..."
            maxLength={500}
            className={inputCls()}
          />
        </Field>

        {/* 상태 */}
        <Field label="상태 *">
          <div className="flex gap-3">
            {STATUS_OPTIONS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => set('status', s)}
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
        </Field>

        {/* Submit error */}
        {(errors as Record<string, string>)._submit && (
          <div className="rounded-xl bg-red-500/10 border border-red-500/20 px-4 py-3">
            <p className="text-sm text-red-400">{(errors as Record<string, string>)._submit}</p>
          </div>
        )}

        {/* Actions */}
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
