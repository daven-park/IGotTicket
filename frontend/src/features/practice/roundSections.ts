import { allocateSeats, MAX_ROUND_SEATS, type Venue } from './engine';
import type { PracticeSeat } from './usePracticeContent';

export const MAX_OVERVIEW_SEATS = MAX_ROUND_SEATS;

export interface RoundSection {
  id: string;
  label: string;
  openCount: number;
}

export function getRoundSections(venue: Venue, seats: PracticeSeat[] | null, totalSeats: number, openSeats: number[]): RoundSection[] {
  if (seats) {
    const sections = new Map<string, RoundSection>();
    seats.forEach((seat, index) => {
      const section = sections.get(seat.section) ?? { id: seat.section, label: seat.section, openCount: 0 };
      if (openSeats.includes(index)) section.openCount++;
      sections.set(seat.section, section);
    });
    return [...sections.values()];
  }
  let offset = 0;
  return allocateSeats(venue, totalSeats).map((allocation, index) => {
    const firstSeat = offset;
    offset += allocation.count;
    return {
      id: allocation.sectionId,
      label: venue.sections[index].label,
      openCount: openSeats.filter((seat) => seat >= firstSeat && seat < offset).length,
    };
  });
}
