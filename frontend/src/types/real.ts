export type RealFlow = 'nol' | 'melon' | 'yes24';
export type RealZone = 'VIP' | 'A' | 'B' | 'C' | 'D' | 'E' | 'F';
export type RealGrade = 'VIP' | 'R' | 'S';

export type RealRound = { round: 1 | 2 | 3; startsAt: string };

export type RealTemplate = {
  templateId: string;
  artist: string;
  title: string;
  venue: string;
  flow: RealFlow;
  imageUrl: null;
  rounds: RealRound[];
  exclusiveSale?: boolean | null;
  intermissionMinutes?: number | null;
};

export type RealTemplates = {
  templates: RealTemplate[];
  seatOptions: { seatCount: number; available: boolean }[];
  botOptions: (1000 | 3000)[];
  waitOptions: (1 | 3 | 5)[];
  defaultWaitMinutes: 5;
};

export type RealRoomCreateRequest = {
  templateId: string;
  seatCount: number;
  botCount: 1000 | 3000;
  waitMinutes?: 1 | 3 | 5;
};

export type RealRoom = {
  roomId: number;
  openAt: string;
  expiresAt: string;
  briefing: RealTemplate & {
    targetRound: 1 | 2 | 3;
    targetZone: RealZone;
    fallbackZone: RealZone;
    seats: number;
    competitors: number;
  };
} & (
  | { status: 'WAITING' | 'OPEN'; concertId: number }
  | { status: 'CLOSED'; concertId: number | null }
);

export type RealResult = {
  mode?: 'PERSONAL';
  outcome: 'SUCCESS' | 'SOLD_OUT' | 'NOT_FINISHED';
  clickMs: number | null;
  queuePosition: number | null;
  queueTotal: number | null;
  estimatedQueueWaitSeconds?: number | null;
  realCount: 1;
  botCount: number;
  seat: { grade: RealGrade; section: RealZone; row: string; number: number } | null;
  totalMs: number | null;
};

export type RealPublicBriefing = RealRoom['briefing'] & { seats: 500 };

export type RealPublicRound = {
  roundId: number;
  status: 'WAITING' | 'OPEN';
  openAt: string;
  briefing: RealPublicBriefing;
  joinedCount: number;
  joined: boolean;
};

export type RealPublicDetail = RealRoom & {
  mode: 'PUBLIC';
  briefing: RealPublicBriefing;
};

export type RealPublicResult = Omit<RealResult, 'mode' | 'realCount'> & {
  mode: 'PUBLIC';
  realCount: number;
};

export type RealRoundRank = { rank: number; clickMs: number; totalMs: number };

export type RealRoundRanking = {
  securedCount: number;
  realCount: number;
  items: (RealRoundRank & { nickname: string })[];
  me: RealRoundRank | null;
};

export type RealErrorCode =
  | 'TICKET_NOT_OPEN'
  | 'REAL_ROOM_ACTIVE'
  | 'REAL_SEATS_LOCKED'
  | 'REAL_ROOM_CLOSED'
  | 'REAL_BOOKING_FINAL'
  | 'REAL_ROUND_JOIN_CLOSED'
  | 'REAL_ALREADY_SECURED'
  | 'REAL_BET_INVALID'
  | 'REAL_BET_DIFFICULTY_LOCKED'
  | 'REAL_BET_CLOSED'
  | 'REAL_BET_DUPLICATE'
  | 'REAL_BET_DAILY_LIMIT';

export type RealBetTarget = 'SEAT' | 'TOP30' | 'TOP10';

export type RealBetRequest = { target: RealBetTarget; stake: number };

export type RealBet = RealBetRequest & {
  id: number;
  roomId: number;
  multiplier: number;
  status: 'PLACED' | 'WON' | 'LOST';
  createdAt: string;
  settledAt: string | null;
};
