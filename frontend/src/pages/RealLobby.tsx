import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { createRealRoom, getActiveRealRoom, getRealErrorCode, getRealTemplates } from '../api/real';
import PublicRoundCard from '../features/real/round/PublicRoundCard';
import type { RealRoom, RealRoomCreateRequest, RealTemplates } from '../types/real';

const action = 'block w-full rounded-lg bg-brand-600 px-4 py-3 text-center text-sm font-bold text-white enabled:hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-55';
const select = 'mt-2 w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-800';
const formatNumber = new Intl.NumberFormat('ko-KR');

export default function RealLobby() {
  const [options, setOptions] = useState<RealTemplates | null>(null);
  const [activeRoom, setActiveRoom] = useState<RealRoom | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let current = true;
    void Promise.allSettled([getRealTemplates(), getActiveRealRoom()]).then(([templates, active]) => {
      if (!current) return;
      if (active.status === 'fulfilled') setActiveRoom(active.value);
      if (templates.status === 'fulfilled') setOptions(templates.value);
      if (templates.status === 'rejected' || active.status === 'rejected') {
        setError('방 설정을 불러오지 못했습니다.');
      }
      setLoading(false);
    });
    return () => { current = false; };
  }, [retry]);

  return (
    <div className="min-h-[calc(100dvh-4rem)] bg-slate-50 px-4 py-8 text-slate-900 sm:py-12 dark:bg-slate-950 dark:text-slate-100">
      <div className="mx-auto max-w-2xl has-[#real-public]:max-w-5xl">
        <h1 className="mb-6 text-2xl font-bold sm:text-3xl">실전 모의 티켓팅</h1>
        <div className="grid items-start gap-4 md:has-[#real-public]:grid-cols-2">
          <section aria-labelledby="real-personal" className="rounded-xl border border-slate-200 bg-white p-4 sm:p-7 dark:border-slate-700 dark:bg-slate-900">
            <h2 id="real-personal" className="mb-5 text-lg font-bold">개인 모드</h2>
            {loading ? <p role="status">방 설정을 불러오는 중입니다.</p> : (
              activeRoom ? (
                <Link className={action} to={`/real/${activeRoom.roomId}`}>진행 중인 방으로 이동</Link>
              ) : error ? (
                <>
                  <p role="alert">{error}</p>
                  <button type="button" className="mt-3 text-sm font-semibold underline" onClick={() => {
                    setError('');
                    setLoading(true);
                    setRetry((count) => count + 1);
                  }}>다시 불러오기</button>
                </>
              ) : options && <RoomForm options={options} onActiveRoom={setActiveRoom} />
            )}
          </section>
          <PublicRoundCard actionClassName={action} />
        </div>
      </div>
    </div>
  );
}

function RoomForm({ options, onActiveRoom }: { options: RealTemplates; onActiveRoom: (room: RealRoom) => void }) {
  const navigate = useNavigate();
  const [templateId, setTemplateId] = useState(options.templates[0]?.templateId ?? '');
  const [seatCount, setSeatCount] = useState(options.seatOptions.find((option) => option.available)?.seatCount);
  const [botCount, setBotCount] = useState(options.botOptions[0]);
  const [waitMinutes, setWaitMinutes] = useState<RealTemplates['waitOptions'][number]>(options.defaultWaitMinutes);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState('');
  const seatAvailable = options.seatOptions.some((option) => option.seatCount === seatCount && option.available);
  const ratio = seatCount === undefined ? '—' : `${((botCount + 1) / seatCount).toFixed(2)}:1`;

  async function createRoom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (creating || !templateId || !seatAvailable || seatCount === undefined) return;
    setCreating(true);
    setError('');
    try {
      const room = await createRealRoom({ templateId, seatCount, botCount, waitMinutes });
      navigate(`/real/${room.roomId}`);
    } catch (err) {
      const code = getRealErrorCode(err);
      if (code === 'REAL_ROOM_ACTIVE') {
        const room = await getActiveRealRoom().catch(() => null);
        if (room) {
          onActiveRoom(room);
          return;
        }
      }
      setError(code === 'REAL_SEATS_LOCKED' ? '선택한 좌석 수는 아직 열리지 않았습니다.' : '방을 만들지 못했습니다. 다시 시도해 주세요.');
    } finally {
      setCreating(false);
    }
  }

  return (
    <form onSubmit={createRoom} className="grid gap-5">
      <label className="block min-w-0 text-sm font-semibold">
        공연 및 장소
        <select className={select} value={templateId} onChange={(event) => setTemplateId(event.currentTarget.value)}>
          {options.templates.map((template) => (
            <option key={template.templateId} value={template.templateId}>{template.title} / {template.venue}</option>
          ))}
        </select>
      </label>
      <fieldset aria-describedby="real-seat-limit" className="min-w-0">
        <legend className="mb-2 text-sm font-semibold">좌석 수</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {options.seatOptions.map((option) => (
            <label key={option.seatCount} className="flex min-h-14 cursor-pointer flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-slate-200 px-2 py-2 text-sm has-checked:border-brand-600 has-disabled:cursor-not-allowed has-disabled:bg-slate-100 dark:border-slate-700 dark:has-disabled:bg-slate-800">
              <input
                type="radio"
                name="seats"
                className="accent-brand-600"
                disabled={!option.available}
                checked={seatCount === option.seatCount}
                onChange={() => setSeatCount(option.seatCount)}
              />
              <span>{formatNumber.format(option.seatCount)}석</span>
              {!option.available && <span className="rounded bg-slate-200 px-1.5 py-0.5 text-xs text-slate-700 dark:bg-slate-700 dark:text-slate-200">추후 예정</span>}
            </label>
          ))}
        </div>
        <p id="real-seat-limit" className="mt-2 text-xs text-slate-600 dark:text-slate-300">3,000석 이상은 부하 테스트로 확인한 뒤 엽니다</p>
      </fieldset>
      <div className="grid grid-cols-2 gap-3">
        <label className="min-w-0 text-sm font-semibold">
          봇 수
          <select className={select} value={botCount} onChange={(event) => setBotCount(Number(event.currentTarget.value) as RealRoomCreateRequest['botCount'])}>
            {options.botOptions.map((count) => <option key={count} value={count}>{formatNumber.format(count)}명</option>)}
          </select>
        </label>
        <label className="min-w-0 text-sm font-semibold">
          대기 시간
          <select className={select} value={waitMinutes} onChange={(event) => setWaitMinutes(Number(event.currentTarget.value) as typeof waitMinutes)}>
            {options.waitOptions.map((minutes) => <option key={minutes} value={minutes}>{minutes}분</option>)}
          </select>
        </label>
      </div>
      <div className="flex items-center justify-between rounded-lg bg-slate-100 px-4 py-3 text-sm dark:bg-slate-800">
        <span id="real-ratio">경쟁률</span>
        <output aria-labelledby="real-ratio" className="font-bold tabular-nums">{ratio}</output>
      </div>
      {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
      <button className={action} disabled={creating || !templateId || !seatAvailable}>
        {creating ? '방을 만드는 중입니다' : '방 만들고 공연 정보 보기'}
      </button>
    </form>
  );
}
