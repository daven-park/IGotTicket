import { apiClient } from './axios';
import { ApiResponse, PageResponse } from '../types/common';
import { ExternalConcert, ExternalConcertQuery } from '../types/externalConcert';

/** AGG-14: source is omitted for "all sources". Errors propagate to the caller. */
export const getExternalConcerts = async ({
  source,
  page,
  size,
}: ExternalConcertQuery): Promise<PageResponse<ExternalConcert>> => {
  const res = await apiClient.get<ApiResponse<PageResponse<ExternalConcert>>>('/api/external-concerts', {
    params: { source, page, size },
  });
  return res.data.data;
};
