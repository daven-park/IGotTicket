import { createContext, useContext, useLayoutEffect, useMemo, useState, type ReactNode } from 'react';
import { adoptPet, buyPetItem, collectPetRewards, getPet } from '../../api/pet';
import { POINTS_BALANCE_UPDATED, type PointsBalanceUpdate } from '../../api/points';
import { usePetCollection } from '../../hooks/usePetCollection';
import { useAuthStore } from '../../store/authStore';
import type { PetItemId, PetReward, PetSpecies, PetState } from '../../types/pet';

interface PetActions {
  load: () => Promise<void>;
  adopt: (species: PetSpecies) => Promise<void>;
  buy: (itemId: PetItemId, requestId: string) => Promise<void>;
}

interface PetSnapshot {
  state: PetState;
  reward?: PetReward;
}

const PetContext = createContext<(PetActions & Partial<PetSnapshot>) | null>(null);

export function PetSession({ children }: { children: ReactNode }) {
  const userId = useAuthStore((state) => state.user?.id);
  const refreshToken = useAuthStore((state) => state.refreshToken);
  const [snapshot, setSnapshot] = useState<(PetSnapshot & { session: object })>();

  const session = useMemo(() => {
    const lifetime = { active: false };
    let pending = Promise.resolve();

    // Sequence reads and mutations so an older response cannot overwrite a newer pet state.
    function run(request: () => Promise<PetSnapshot>) {
      const operation = pending.then(async () => {
        if (userId === undefined || !lifetime.active) return;
        const { state, reward } = await request();
        if (!lifetime.active) return;

        setSnapshot((previous) => ({
          session: lifetime,
          state,
          reward: reward?.hours ? reward : previous?.session === lifetime ? previous.reward : undefined,
        }));

        const event: PointsBalanceUpdate = new CustomEvent(POINTS_BALANCE_UPDATED, {
          detail: { userId, balance: state.balance },
        });
        window.dispatchEvent(event);
      });
      pending = operation.catch(() => {});
      return operation;
    }

    return {
      lifetime,
      load: () => run(async () => ({ state: await getPet() })),
      adopt: (species: PetSpecies) => run(async () => ({ state: await adoptPet(species) })),
      buy: (itemId: PetItemId, requestId: string) => run(() => buyPetItem(itemId, requestId)),
      collect: () => run(collectPetRewards),
    };
  }, [userId, refreshToken]);

  useLayoutEffect(() => {
    session.lifetime.active = true;
    return () => { session.lifetime.active = false; };
  }, [session]);

  usePetCollection(userId !== undefined, session.collect);

  const current = snapshot?.session === session.lifetime ? snapshot : undefined;
  return <PetContext.Provider value={{ ...session, ...current }}>{children}</PetContext.Provider>;
}

export function usePetSession() {
  return useContext(PetContext)!;
}
