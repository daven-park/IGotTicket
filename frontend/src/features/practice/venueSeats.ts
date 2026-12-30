export interface Section {
  id: string;
  level: string;
  /** 0은 플로어, 1부터 무대에서 가까운 층이다. */
  tier: number;
  seats: number;
  cols: number;
}

export interface VenueLayout {
  sections: Section[];
  /** 층마다 첫 구역이 시작하는 각도. 0은 무대가 있는 12시, 시계 방향이다. */
  starts: number[];
  note: string;
}

// KSPO DOME 공식 시설 안내의 구역별 좌석 수. 1구역과 23구역부터 번호 순서다.
const KSPO_SECOND = [
  282, 282, 282, 282, 292, 292, 292, 292, 292, 292, 292,
  282, 282, 282, 282, 310, 310, 311, 311, 312, 310, 308,
];
const KSPO_THIRD = [
  417, 270, 236, 217, 248, 247, 244, 259, 306, 326, 250, 245, 326, 306, 269, 241,
  248, 248, 219, 245, 277, 288, 329, 221, 206, 116, 104, 176, 160, 233,
];

function section(id: string, level: string, tier: number, seats: number): Section {
  return { id, level, tier, seats, cols: Math.max(10, Math.round(Math.sqrt(seats * 1.5))) };
}

function split(total: number, ids: string[], level: (id: string) => string, tier: (id: string) => number): Section[] {
  return ids.map((id, index) => section(id, level(id), tier(id),
    Math.floor(total / ids.length) + (index < total % ids.length ? 1 : 0)));
}

function range(from: number, to: number): string[] {
  return Array.from({ length: to - from + 1 }, (_, index) => String(from + index));
}

const floor = (total: number, ids: string[]) => split(total, ids, () => '플로어', () => 0);
const firstDigit = (id: string) => Number(id[0]);

const kspo: VenueLayout = {
  sections: [
    ...floor(1051, ['F1', 'F2', 'F3', 'F4', 'F5', 'F6']),
    ...KSPO_SECOND.map((seats, index) => section(String(index + 1), '2층', 1, seats)),
    ...KSPO_THIRD.map((seats, index) => section(String(index + 23), '3층', 2, seats)),
  ],
  starts: [0, 0],
  note: '2층과 3층은 KSPO DOME이 공개한 구역별 좌석 수예요. 플로어 구성, 열과 번호, 무대 위치는 연습용이에요.',
};

// 내야 구역의 가운데가 무대 맞은편에 오도록 돌린다.
const facing = (infield: number, count: number) => 180 - infield / 2 / count * 360;
const gocheok: VenueLayout = {
  sections: [
    ...floor(2400, ['F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8']),
    ...split(16601, [...range(101, 132), ...range(201, 222), ...range(301, 334), ...range(401, 435)],
      (id) => `${id[0]}층`, firstDigit),
  ],
  starts: [facing(14, 32), facing(10, 22), facing(22, 34), facing(24, 35)],
  note: '관람석 16,601석과 구역 번호는 고척스카이돔 공개 자료를 따랐어요. 구역별 좌석 수와 플로어, 무대 위치는 연습용이에요.',
};

const inspire: VenueLayout = {
  sections: [
    ...floor(1800, ['A', 'B', 'C', 'D', 'E', 'F']),
    ...split(13200, [...range(101, 115), ...range(201, 215), ...range(301, 315)],
      (id) => `${id[0]}층`, firstDigit),
  ],
  // 12번 구역이 무대 정면이다.
  starts: [facing(23, 15), facing(23, 15), facing(23, 15)],
  note: '최대 15,000석을 기준으로 나눈 연습용 배치예요. 구역별 좌석 수는 공개된 공식 자료가 없어요.',
};

export function venueLayout(venue: string): VenueLayout {
  if (venue === 'KSPO DOME') return kspo;
  return venue === '고척스카이돔' ? gocheok : inspire;
}

export function venueSections(venue: string): Section[] {
  return venueLayout(venue).sections;
}

export function totalSeats(venue: string): number {
  return venueSections(venue).reduce((sum, { seats }) => sum + seats, 0);
}
