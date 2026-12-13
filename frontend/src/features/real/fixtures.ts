import type { RealRoom, RealTemplate, RealTemplates } from '../../types/real';

export const template: RealTemplate = {
  templateId: 'last-train',
  title: '노을빛 소년단 2027 투어 〈LAST TRAIN〉',
  artist: '노을빛 소년단',
  venue: 'KSPO DOME',
  flow: 'nol',
  imageUrl: null,
  rounds: [
    { round: 1, startsAt: '2027-01-15T19:00:00+09:00' },
    { round: 2, startsAt: '2027-01-16T18:00:00+09:00' },
    { round: 3, startsAt: '2027-01-17T17:00:00+09:00' },
  ],
};

export const room = {
  roomId: 42,
  concertId: 84,
  status: 'WAITING',
  openAt: '2027-01-01T11:00:00Z',
  expiresAt: '2027-01-01T11:30:00Z',
  briefing: { ...template, targetRound: 2, targetZone: 'VIP', fallbackZone: 'B', seats: 300, competitors: 1001 },
} satisfies RealRoom;

export const templates: RealTemplates = {
  templates: [
    template,
    {
      ...template,
      templateId: 'wave-band',
      title: '파도타기 밴드 2027 단독 공연',
      artist: '파도타기 밴드',
      venue: '올림픽홀',
      flow: 'yes24',
    },
  ],
  seatOptions: [300, 500, 1000, 3000, 5000, 10000].map((seatCount) => ({ seatCount, available: seatCount <= 1000 })),
  botOptions: [1000, 3000],
  waitOptions: [1, 3, 5],
  defaultWaitMinutes: 5,
};
