import { useEffect, useState } from 'react';
import { getConcerts, getSeats } from '../../api/concert';
import type { Concert, Seat } from '../../types/concert';
import { VENUES, CHALLENGE_VENUE_ORDER, type VenueId } from './engine';

export type PracticeSeat = Pick<Seat, 'id' | 'section' | 'row' | 'number' | 'grade'>;
export interface PracticePoster {
  imageUrl: string;
  title: string;
}
export interface PracticeContent {
  seats: PracticeSeat[] | null;
  posters: PracticePoster[];
}
export type VenueContents = Partial<Record<VenueId, PracticeContent>>;

const CONCERT_PAGE_SIZE = 100;
export const DEFAULT_PRACTICE_CONTENT: PracticeContent = { seats: null, posters: [] };

async function loadConcerts(): Promise<Concert[]> {
  const firstPage = await getConcerts(undefined, 0, CONCERT_PAGE_SIZE);
  const concerts = [...firstPage.content];
  for (let page = 1; page < firstPage.totalPages; page++) {
    const nextPage = await getConcerts(undefined, page, CONCERT_PAGE_SIZE);
    concerts.push(...nextPage.content);
  }
  return concerts;
}

function findRepresentative(concerts: Concert[], venueId: VenueId): Concert | undefined {
  const venue = VENUES.find((entry) => entry.id === venueId)!;
  const matching = concerts.filter((concert) => concert.venue === venue.name);
  const active = matching.find((concert) => concert.status !== 'ENDED');
  if (active) return active;
  return matching.filter((concert) => concert.status === 'ENDED')
    .sort((left, right) => Date.parse(right.concertDate) - Date.parse(left.concertDate))[0];
}

interface ContentState {
  venueId: VenueId;
  challenge: boolean;
  loading: boolean;
  content: PracticeContent;
  byVenue: VenueContents;
  message: string;
}

async function loadContent(venueId: VenueId): Promise<Pick<ContentState, 'content' | 'message'>> {
  let concerts: Concert[];
  try {
    concerts = await loadConcerts();
  } catch {
    return { content: DEFAULT_PRACTICE_CONTENT, message: '콘텐츠를 불러오지 못해 기본 콘텐츠로 연습합니다.' };
  }
  const posters = concerts.filter((concert) => concert.status !== 'ENDED' && concert.imageUrl?.trim())
    .map((concert) => ({ imageUrl: concert.imageUrl!, title: concert.title }));
  const representative = findRepresentative(concerts, venueId);
  if (!representative) return { content: { seats: null, posters }, message: '' };
  try {
    const sourceSeats = await getSeats(representative.id);
    // 실시간 판매 상태와 가격은 게임 콘텐츠에 전달하지 않는다.
    const seats: PracticeSeat[] = sourceSeats.map(({ id, section, row, number, grade }) => ({ id, section, row, number, grade }));
    seats.sort((left, right) => left.section.localeCompare(right.section, 'ko')
      || left.row.localeCompare(right.row, 'ko', { numeric: true }) || left.number - right.number);
    return {
      content: { seats: seats.length > 0 ? seats : null, posters },
      message: seats.length > 0 ? '' : '공연 좌석이 없어 기본 좌석 구조로 연습합니다.',
    };
  } catch {
    return { content: { seats: null, posters }, message: '좌석을 불러오지 못해 기본 좌석 구조로 연습합니다.' };
  }
}

export function usePracticeContent(venueId: VenueId, challenge = false) {
  const [state, setState] = useState<ContentState>({
    venueId, challenge, loading: true, content: DEFAULT_PRACTICE_CONTENT, byVenue: {}, message: '',
  });
  useEffect(() => {
    let cancelled = false;
    setState({ venueId, challenge, loading: true, content: DEFAULT_PRACTICE_CONTENT, byVenue: {}, message: '' });
    const venueIds = challenge ? CHALLENGE_VENUE_ORDER : [venueId];
    void Promise.all(venueIds.map(async (id) => ({ id, ...await loadContent(id) }))).then((results) => {
      if (cancelled) return;
      const byVenue = Object.fromEntries(results.map((result) => [result.id, result.content]));
      setState({
        venueId, challenge, loading: false, byVenue, content: byVenue[venueId] ?? DEFAULT_PRACTICE_CONTENT,
        message: results.map((result) => result.message).filter(Boolean).join(' '),
      });
    });
    return () => { cancelled = true; };
  }, [venueId, challenge]);
  return { ...state, loading: state.loading || state.venueId !== venueId || state.challenge !== challenge };
}
