export type PetSpecies = 'CAT' | 'RABBIT' | 'SLIME';
export type PetItemId = 'SNACK' | 'MEAL' | 'RIBBON';

export interface PetProfile {
  species: PetSpecies;
  level: number;
  xp: number;
  xpToNextLevel: number;
  decorationId: 'RIBBON' | null;
}

export interface PetShopItem {
  itemId: PetItemId;
  kind: 'FOOD' | 'DECORATION';
  price: number;
  xp: number;
}

export interface PetState {
  pet: PetProfile | null;
  balance: number;
  idle: { pointsEarnedToday: number; dailyPointCap: number };
  species: PetSpecies[];
  shop: PetShopItem[];
}

export interface PetPurchaseResult {
  state: PetState;
  purchase: { itemId: PetItemId; pointsSpent: number; xpGained: number };
}

export interface PetReward {
  hours: number;
  pointsGranted: number;
  xpGained: number;
}

export interface PetCollectResult {
  state: PetState;
  reward: PetReward;
}
