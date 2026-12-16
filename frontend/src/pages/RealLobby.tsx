import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { getMyPoints } from '../api/points';
import { createRealRoom, getActiveRealRoom, getRealErrorCode, getRealTemplates } from '../api/real';
import PublicRoundCard from '../features/real/round/PublicRoundCard';
import type { PointsToday } from '../types/points';
import type { RealRoom, RealTemplates } from '../types/real';

const action = 'block w-full bg-[#e8003d] p-4 text-center font-extrabold text-white hover:bg-[#c20033] disabled:cursor-not-allowed disabled:opacity-55';
const publicAction = 'block w-full bg-white p-4 text-center font-extrabold text-[#0a0a0a] hover:bg-[#f5f5f7] disabled:cursor-not-allowed disabled:opacity-55';
const legend = 'mb-2.5 text-sm font-bold';
const chipGroup = 'flex flex-wrap gap-2';
const formatNumber = new Intl.NumberFormat('ko-KR');
const formatMultiplier = new Intl.NumberFormat('ko-KR', { minimumFractionDigits: 1, maximumFractionDigits: 2 });

export default function RealLobby() {
  const [options, setOptions] = useState<RealTemplates | null>(null);
  const [activeRoom, setActiveRoom] = useState<RealRoom | null>(null);
  const [pointsToday, setPointsToday] = useState<PointsToday | 'unavailable' | null>(null);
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

  useEffect(() => {
    let current = true;
    void getMyPoints().then(({ today }) => {
      if (current) setPointsToday(today);
    }).catch(() => {
      if (current) setPointsToday('unavailable');
    });
    return () => { current = false; };
  }, []);

  return (
    <div className="font-logo min-h-[calc(100dvh-4rem)] bg-[var(--color-bg)] px-4 pt-5 pb-16 text-[var(--color-text)] sm:px-8 sm:pt-8">
      <div className="mx-auto max-w-[1216px]">
        <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div className="min-w-0">
            <nav aria-label="현재 위치" className="flex flex-wrap items-center gap-x-2 text-[13px] text-[var(--color-text-muted)]">
              <Link className="inline-flex min-h-11 items-center hover:text-[var(--color-primary)] hover:underline" to="/">
                티켓팅 연습
              </Link>
              <span aria-hidden="true">/</span>
              <span aria-current="page">실전 모의 티켓팅</span>
            </nav>
            <h1 className="text-[28px] leading-tight font-extrabold tracking-tight sm:text-4xl">실전 모의 티켓팅</h1>
            <p className="mt-2 text-[15px] text-[var(--color-text-muted)]">
              가상 공연이 새로 열립니다. 대기열을 지나 봇들과 실제 좌석을 두고 겨룹니다.
            </p>
          </div>
          {pointsToday && (
            <p className="text-sm text-[var(--color-text-muted)]">
              {pointsToday === 'unavailable' ? '오늘 포인트 받는 개인 모드 정보를 불러오지 못했습니다.' : (
                <>
                  오늘 포인트 받는 개인 모드{' '}
                  <strong className="text-[var(--color-text)]">
                    {formatNumber.format(pointsToday.personalPaidRounds)} / {formatNumber.format(pointsToday.personalCap)}판
                  </strong>
                </>
              )}
            </p>
          )}
        </header>
        <div className="grid gap-6 min-[1088px]:has-[#real-public]:grid-cols-[minmax(0,1fr)_400px]">
          <section aria-labelledby="real-personal" className="flex min-w-0 flex-col gap-6 border border-[var(--color-border)] p-4 sm:p-8">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-2">
              <h2 id="real-personal" className="text-2xl font-extrabold">개인 모드</h2>
              <p className="text-sm text-[var(--color-text-muted)]">나 + 봇, 언제든 시작, 방은 오픈 30분 뒤 닫힘</p>
            </div>
            {loading ? <p role="status">방 설정을 불러오는 중입니다.</p> : (
              activeRoom ? (
                <Link className={action} to={`/real/${activeRoom.roomId}`}>진행 중인 방으로 이동</Link>
              ) : error ? (
                <>
                  <p role="alert">{error}</p>
                  <button type="button" className="min-h-11 self-start text-sm font-semibold underline" onClick={() => {
                    setError('');
                    setLoading(true);
                    setRetry((count) => count + 1);
                  }}>다시 불러오기</button>
                </>
              ) : options && <RoomForm options={options} onActiveRoom={setActiveRoom} />
            )}
          </section>
          <PublicRoundCard actionClassName={publicAction} />
        </div>
      </div>
    </div>
  );
}

function OptionChip({ name, checked, disabled, onChange, children }: {
  name: string;
  checked: boolean;
  disabled?: boolean;
  onChange: () => void;
  children: ReactNode;
}) {
  return (
    <label
      title={disabled ? '부하 테스트 후 열립니다' : undefined}
      className={`flex min-h-11 max-w-full flex-col justify-center border px-3.5 py-1.5 text-[15px] wrap-break-word
        has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-[var(--color-primary)]
        ${disabled
          ? 'cursor-not-allowed border-dashed border-[#c7c7cc] bg-[#f5f5f7] text-[#666666] dark:border-[var(--color-border)] dark:bg-[var(--color-surface)] dark:text-[var(--color-text-muted)]'
          : 'cursor-pointer border-[#c7c7cc] hover:border-[var(--color-text)] dark:hover:border-[var(--color-text)] has-checked:border-[var(--color-text)] has-checked:bg-[var(--color-text)] has-checked:font-bold has-checked:text-[var(--color-bg)] dark:border-[var(--color-border)] dark:has-checked:border-[var(--color-text)]'}`}
    >
      <input type="radio" name={name} className="sr-only" checked={checked} disabled={disabled} onChange={onChange} />
      <span>{children}</span>
      {disabled && <span className="text-[11px] font-bold">추후 예정</span>}
    </label>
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
  const competitors = botCount + 1;
  const ratio = seatCount === undefined ? '—' : `약 ${formatNumber.format(Math.round(competitors / seatCount))} : 1`;
  // PointsService calculates the personal reward multiplier in whole hundredths.
  const multiplier = seatCount === undefined ? '—' : `×${formatMultiplier.format(
    Math.min(200, 100 + Math.floor(5 * competitors / seatCount)) / 100,
  )}`;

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
    <form onSubmit={createRoom} className="flex flex-1 flex-col gap-6">
      <fieldset className="min-w-0">
        <legend className={legend}>공연장</legend>
        <div className={chipGroup}>
          {options.templates.map((template) => (
            <OptionChip key={template.templateId} name="venue" checked={templateId === template.templateId} onChange={() => setTemplateId(template.templateId)}>
              {template.venue}
            </OptionChip>
          ))}
        </div>
      </fieldset>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,220px),1fr))] gap-5">
        <fieldset aria-describedby="real-seat-limit" className="min-w-0">
          <legend className={legend}>좌석 수</legend>
          <div className={chipGroup}>
            {options.seatOptions.map((option) => (
              <OptionChip
                key={option.seatCount}
                name="seats"
                disabled={!option.available}
                checked={seatCount === option.seatCount}
                onChange={() => setSeatCount(option.seatCount)}
              >
                {formatNumber.format(option.seatCount)}석
              </OptionChip>
            ))}
          </div>
          <p id="real-seat-limit" className="mt-2.5 text-xs text-[var(--color-text-muted)]">3,000석 이상은 부하 테스트로 확인한 뒤 엽니다</p>
        </fieldset>
        <fieldset className="min-w-0">
          <legend className={legend}>봇 수</legend>
          <div className={chipGroup}>
            {options.botOptions.map((count) => (
              <OptionChip key={count} name="bots" checked={botCount === count} onChange={() => setBotCount(count)}>
                {formatNumber.format(count)}명
              </OptionChip>
            ))}
          </div>
        </fieldset>
        <fieldset className="min-w-0">
          <legend className={legend}>오픈 전 대기</legend>
          <div className={chipGroup}>
            {options.waitOptions.map((minutes) => (
              <OptionChip key={minutes} name="wait" checked={waitMinutes === minutes} onChange={() => setWaitMinutes(minutes)}>
                {minutes}분
              </OptionChip>
            ))}
          </div>
        </fieldset>
      </div>
      <div className="grid grid-cols-2 gap-4 bg-[#f5f5f7] px-4 py-5 sm:px-6 dark:bg-[var(--color-surface)]">
        <div>
          <p id="real-ratio" className="text-[13px] text-[var(--color-text-muted)]">경쟁률</p>
          <output aria-labelledby="real-ratio" className="mt-1 block text-2xl font-extrabold tabular-nums sm:text-[26px]">{ratio}</output>
        </div>
        <div>
          <p id="real-multiplier" className="text-[13px] text-[var(--color-text-muted)]">난이도 배수</p>
          <output aria-labelledby="real-multiplier" className="mt-1 block text-2xl font-extrabold tabular-nums sm:text-[26px]">{multiplier}</output>
        </div>
      </div>
      {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
      <button type="submit" className={`mt-auto ${action}`} disabled={creating || !templateId || !seatAvailable}>
        {creating ? '방을 만드는 중입니다' : '방 만들고 공연 정보 보기'}
      </button>
    </form>
  );
}
