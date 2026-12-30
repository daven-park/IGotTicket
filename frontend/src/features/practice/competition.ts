import { createRng } from './engine';
import type { Section } from './venueSeats';

const saleOrders = new WeakMap<Section, number[]>();

/** 아직 팔리지 않은 좌석을 앞 열에 가까운 순서로 둔다. 앞에서부터 팔린다. */
function saleOrder(section: Section): number[] {
  const cached = saleOrders.get(section);
  if (cached) return cached;
  const seed = Array.from(section.id).reduce((hash, letter) => hash * 31 + letter.charCodeAt(0), section.seats);
  const random = createRng(seed);
  const rows = Math.ceil(section.seats / section.cols);
  const order = Array.from({ length: section.seats }, (_, index) => ({
    id: index + 1,
    priority: Math.floor(index / section.cols) / rows + random(),
  })).sort((left, right) => left.priority - right.priority).map(({ id }) => id);
  const unsold = order.slice(Math.floor(section.seats / 3));
  saleOrders.set(section, unsold);
  return unsold;
}

export function available(section: Section, rank: number, seconds: number): number[] {
  const floor = section.tier === 0;
  const unsold = saleOrder(section);
  const share = (rank / (floor ? 800 : 1400) + Math.max(0, seconds) / (floor ? 4 : 6)) / 16;
  return unsold.slice(Math.min(Math.floor(unsold.length * share), unsold.length - 1));
}

export function seatName(section: Section, id: number): string {
  return `${section.id}구역 ${Math.ceil(id / section.cols)}열 ${(id - 1) % section.cols + 1}번`;
}
