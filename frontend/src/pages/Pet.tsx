import { useEffect, useRef, useState } from 'react';
import { usePetSession } from '../features/pet/PetSession';
import PetSprite, { petNames } from '../features/pet/PetSprite';
import type { PetItemId } from '../types/pet';

const itemNames: Record<PetItemId, string> = { SNACK: '간식', MEAL: '한 끼', RIBBON: '리본' };
const pixelFont = "font-['Press_Start_2P',monospace]";
const panel = 'border-[3px] bg-[#151521] p-4 shadow-[4px_4px_0_#000] sm:p-5';
const action = 'border-2 border-[#35e1ff] px-3 py-2 font-bold enabled:hover:bg-[#222234] disabled:cursor-not-allowed disabled:opacity-50';
const points = (amount: number) => `${amount.toLocaleString('ko-KR')}P`;

export default function Pet() {
  const { state, reward, load, adopt, buy } = usePetSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const requestIds = useRef(new Map<PetItemId, string>());

  const loadError = '펫 정보를 불러오지 못했습니다.';
  useEffect(() => {
    let active = true;
    void load().catch(() => { if (active) setError(loadError); });
    return () => { active = false; };
  }, [load]);

  async function perform(request: () => Promise<void>, failure: string) {
    setBusy(true);
    setError('');
    try {
      await request();
    } catch {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  function purchase(itemId: PetItemId) {
    void perform(async () => {
      const requestId = requestIds.current.get(itemId) ?? crypto.randomUUID();
      requestIds.current.set(itemId, requestId);
      await buy(itemId, requestId);
      requestIds.current.delete(itemId);
    }, '구매를 확인하지 못했습니다. 다시 시도해 주세요.');
  }

  const pet = state?.pet;
  const visibleError = state && error === loadError ? '' : error;
  return (
    <div className="min-h-[calc(100dvh-4rem)] bg-[#0b0b12] px-4 py-8 text-white sm:px-6 sm:py-12">
      <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap" precedence="default" />
      <div className="mx-auto grid max-w-2xl gap-5">
        <h1 className={`${pixelFont} text-2xl leading-relaxed font-bold sm:text-3xl`}>내 펫</h1>
        {visibleError && <p role="alert" className="text-[#ff9db9]">{visibleError}</p>}
        {!state ? (
          error ? (
            <button className={`${action} justify-self-start`} onClick={() => void perform(load, loadError)}>다시 불러오기</button>
          ) : <p role="status">펫 정보를 불러오는 중</p>
        ) : (
          <>
            <p className={`${panel} border-[#ffd23f] text-lg font-bold text-[#ffd23f]`}>잔액 {points(state.balance)}</p>
            {pet ? (
              <>
                <section className={`${panel} border-[#35e1ff]`} aria-labelledby="pet-profile">
                  <div className="flex items-center gap-4">
                    <PetSprite species={pet.species} ribbon={pet.decorationId === 'RIBBON'} />
                    <div>
                      <h2 id="pet-profile" className="text-lg font-bold">{petNames[pet.species]}</h2>
                      <p className={`${pixelFont} text-xs leading-loose text-[#35e1ff]`}>Lv. {pet.level}</p>
                    </div>
                  </div>
                  <div className="mt-3">
                    <p className="text-sm tabular-nums">{pet.xp} / {pet.xpToNextLevel} XP</p>
                    <progress aria-label="경험치" value={pet.xp} max={pet.xpToNextLevel}
                      className="block h-4 w-full border-2 border-[#35e1ff] bg-[#0b0b12] [&::-webkit-progress-bar]:bg-[#0b0b12] [&::-webkit-progress-value]:bg-[#35e1ff] [&::-moz-progress-bar]:bg-[#35e1ff]" />
                  </div>
                </section>
                <section className={`${panel} border-[#67f5b3]`} aria-labelledby="pet-rewards">
                  <h2 id="pet-rewards" className="mb-2 font-bold text-[#67f5b3]">방치 보상</h2>
                  <p>오늘 방치 포인트 (KST) {state.idle.pointsEarnedToday} / {points(state.idle.dailyPointCap)}</p>
                  <p className="mt-1 text-sm" aria-live="polite">최근 수령{' '}
                    <span>{reward ? `${reward.hours}시간, +${points(reward.pointsGranted)}, +${reward.xpGained} XP` : '내역 없음'}</span>
                  </p>
                </section>
                <section className={`${panel} border-[#ffd23f]`} aria-labelledby="pet-shop">
                  <h2 id="pet-shop" className="mb-2 font-bold text-[#ffd23f]">상점</h2>
                  <ul className="divide-y divide-[#353548]">
                    {state.shop.map((item) => {
                      const owned = pet.decorationId === item.itemId;
                      const unaffordable = state.balance < item.price;
                      return (
                        <li key={item.itemId} className="flex flex-wrap items-center justify-between gap-2 py-3">
                          <div>
                            <p className="font-bold">{itemNames[item.itemId]}</p>
                            <p className="text-sm">{points(item.price)}{item.kind === 'FOOD' && `, +${item.xp} XP`}</p>
                          </div>
                          <div className="text-right">
                            <button className={action} disabled={busy || owned || unaffordable}
                              aria-label={`${itemNames[item.itemId]} 구매`} onClick={() => purchase(item.itemId)}>구매</button>
                            {owned ? <p className="mt-1 text-xs">장착 완료</p> : unaffordable && <p className="mt-1 text-xs">잔액 부족</p>}
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              </>
            ) : (
              <section className={`${panel} border-[#35e1ff]`} aria-labelledby="pet-adoption">
                <h2 id="pet-adoption" className="mb-4 font-bold">입양할 펫 선택</h2>
                <ul className="grid grid-cols-3 gap-2 sm:gap-3">
                  {state.species.map((species) => (
                    <li key={species}>
                      <button className={`${action} flex h-full w-full flex-col items-center gap-1 px-0 text-sm`}
                        disabled={busy} onClick={() => void perform(() => adopt(species), '입양하지 못했습니다. 다시 시도해 주세요.')}>
                        <PetSprite species={species} />
                        <span>{petNames[species]}</span>
                        <span className="text-xs text-[#35e1ff]">무료 입양</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  );
}
