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
  /** 플로어 한 줄에 놓는 구역 수. 무대 앞줄부터다. */
  floorRows: number[];
  /** 층마다 구역이 놓이는 각도 범위. 0은 무대가 있는 12시, 시계 방향이다. */
  arcs: [from: number, to: number][];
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

// 고척스카이돔과 인스파이어는 2026-12-30에 조회한 팬 사이트(offmate.kr)의 구역별 좌석 수다.
const GOCHEOK_FLOOR = [
  456, 552, 552, 552, 552, 552, 552, 456, 188, 546, 572, 414, 414, 572, 546, 188, 44, 432, 432, 44,
];
const GOCHEOK_1F = [
  180, 145, 144, 156, 156, 215, 125, 123, 215, 187, 187, 144, 145, 179,
];
const GOCHEOK_2F = [123, 128, 129, 151, 111, 111, 151, 129, 128, 124];
const GOCHEOK_3F = [
  50, 45, 70, 70, 60, 65, 55, 45, 81, 98, 49, 49, 98, 82, 45, 55, 65, 60, 70, 70, 45, 50,
];
const GOCHEOK_4F = [
  163, 181, 214, 205, 251, 226, 257, 204, 211, 268, 253, 270, 277, 253, 267, 211, 204, 261, 226, 238, 205, 214,
  182, 163,
];
const INSPIRE_1F = [
  60, 308, 308, 308, 95, 126, 218, 336, 184, 111, 135, 308, 308, 308, 60,
];
const INSPIRE_2F = [
  227, 176, 176, 176, 234, 298, 330, 250, 322, 295, 236, 220, 220, 220, 222,
];
const INSPIRE_3F = [332, 350, 207, 288, 195, 251, 194, 289];

function level(name: string, tier: number, first: number, seats: number[]): Section[] {
  return seats.map((count, index) => section(String(first + index), name, tier, count));
}

const kspo: VenueLayout = {
  sections: [
    // 공개되지 않은 플로어는 수용인원 15,000석과의 차이 1,051석을 나눈다.
    ...[176, 175, 175, 175, 175, 175].map((seats, index) => section(`F${index + 1}`, '플로어', 0, seats)),
    ...level('2층', 1, 1, KSPO_SECOND),
    ...level('3층', 2, 23, KSPO_THIRD),
  ],
  floorRows: [3, 3],
  arcs: [[0, 360], [0, 360]],
  note: '2층과 3층은 KSPO DOME이 공개한 구역별 좌석 수예요. 플로어 구성, 열과 번호, 무대 위치는 연습용이에요.',
};

const fanCount = '구역별 좌석 수는 팬 사이트 집계 기준이며 공식 수치가 아니에요. 공연마다 판매 구역이 달라요. 열과 번호, 플로어 배열은 연습용이에요.';
const gocheok: VenueLayout = {
  sections: [
    ...GOCHEOK_FLOOR.map((seats, index) => section(`F${index + 1}`, '플로어', 0, seats)),
    ...level('1층', 1, 101, GOCHEOK_1F),
    ...level('2층', 2, 201, GOCHEOK_2F),
    ...level('3층', 3, 301, GOCHEOK_3F),
    ...level('4층', 4, 401, GOCHEOK_4F),
  ],
  floorRows: [8, 8, 4],
  arcs: [[60, 300], [60, 300], [60, 300], [60, 300]],
  note: fanCount,
};

const inspire: VenueLayout = {
  sections: [
    ...['A', 'B', 'C', 'D', 'E', 'F'].map((id) => section(id, '플로어', 0, 340)),
    ...level('1층', 1, 101, INSPIRE_1F),
    ...level('2층', 2, 201, INSPIRE_2F),
    ...level('3층', 3, 308, INSPIRE_3F),
  ],
  floorRows: [2, 2, 2],
  // 3층은 무대 정면 308구역부터 한쪽에만 있다.
  arcs: [[30, 330], [30, 330], [165, 330]],
  note: fanCount,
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
