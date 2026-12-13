export interface PointsToday {
  challengeGranted: number;
  challengeCap: number;
  personalPaidRounds: number;
  personalCap: number;
  betsPlaced?: number;
  betCap?: number;
}

export interface PointsSummary {
  balance: number;
  today: PointsToday;
}

export type MonthlyBetRank = { rank: number; nickname: string; wins: number; wonPoints: number };

export type MonthlyBetRanking = {
  month: string;
  items: MonthlyBetRank[];
  me: MonthlyBetRank | null;
};
