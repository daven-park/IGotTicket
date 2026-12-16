import { apiClient } from './axios';
import { ApiResponse, PageResponse } from '../types/common';
import { ExternalConcert, ExternalConcertQuery, ExternalConcertSource } from '../types/externalConcert';

export interface ExternalConcertPage extends PageResponse<ExternalConcert> {
  lastSeenBySource?: Record<ExternalConcertSource, string | null> | null;
}

/** AGG-14: source is omitted for "all sources". Errors propagate to the caller. */
export const getExternalConcerts = async ({
  source,
  page,
  size,
  startFrom,
  startTo,
}: ExternalConcertQuery): Promise<ExternalConcertPage> => {
  const res = await apiClient.get<ApiResponse<ExternalConcertPage>>('/api/external-concerts', {
    params: {
      source,
      page,
      size,
      ...(startFrom === undefined ? {} : { startFrom }),
      ...(startTo === undefined ? {} : { startTo }),
    },
  });
  return res.data.data;
};
