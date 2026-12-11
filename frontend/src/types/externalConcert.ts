/** Listing collected from an external ticket site (GET /api/external-concerts, AGG-13). */
export type ExternalConcertSource = 'NOL_TICKET' | 'INTERPARK' | 'MELON_TICKET' | 'YES24';

export interface ExternalConcert {
  id: number;
  source: ExternalConcertSource;
  externalId: string;
  title: string;
  venue: string | null;
  startDate: string; // yyyy-MM-dd
  endDate: string; // yyyy-MM-dd
  posterUrl: string | null;
  detailUrl: string;
  lastSeenAt: string; // ISO LocalDateTime
}

export interface ExternalConcertQuery {
  source?: ExternalConcertSource;
  page: number;
  size: number;
  startFrom?: string; // yyyy-MM-dd
  startTo?: string; // yyyy-MM-dd
}
