import { createRng } from './engine';
import type { Section } from './venueSeats';

const saleOrders = new WeakMap<Section, number[]>();

/** 처음부터 팔려 있는 3분의 1을 뺀 좌석을 팔리는 순서로 둔다. */
function saleOrder(section: Section): number[] {
  const cached = saleOrders.get(section);
  if (cached) return cached;
  const seed = Array.from(section.id).reduce((hash, letter) => hash * 31 + letter.charCodeAt(0), section.seats);
  const random = createRng(seed);
  const rows = Math.ceil(section.seats / section.cols);
  const seats = Array.from({ length: section.seats }, (_, index) => (
    { id: index + 1, row: Math.floor(index / section.cols), luck: random() }
  ));
  const unsold = seats
    .sort((left, right) => left.row / rows + left.luck - right.row / rows - right.luck)
    .slice(Math.floor(section.seats / 3))
    .sort((left, right) => left.row - right.row || left.luck - right.luck)
    .map(({ id }) => id);
  saleOrders.set(section, unsold);
  return unsold;
}

export function available(section: Section, rank: number, seconds: number): number[] {
  const floor = section.tier === 0;
  const unsold = saleOrder(section);
  const steps = Math.floor(rank / (floor ? 800 : 1400)) + Math.floor(Math.max(0, seconds) / (floor ? 4 : 6));
  return unsold.slice(Math.min(Math.floor(unsold.length * steps / 16), unsold.length - 1));
}

export function seatName(section: Section, id: number): string {
  return `${section.id}구역 ${Math.ceil(id / section.cols)}열 ${(id - 1) % section.cols + 1}번`;
}
