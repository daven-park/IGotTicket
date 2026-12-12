export interface PointsToday {
  challengeGranted: number;
  challengeCap: number;
  personalPaidRounds: number;
  personalCap: number;
}

export interface PointsSummary {
  balance: number;
  today: PointsToday;
}
