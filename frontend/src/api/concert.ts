import { apiClient } from './axios';
import { Concert, Seat } from '../types/concert';
import { ApiResponse, PageResponse } from '../types/common';

export const getConcerts = async (
  search?: string,
  page = 0,
  size = 10
): Promise<PageResponse<Concert>> => {
  const res = await apiClient.get<ApiResponse<PageResponse<Concert>>>('/api/concerts', {
    params: { search, page, size },
  });
  return res.data.data;
};

export const getConcertById = async (id: number): Promise<Concert> => {
  const res = await apiClient.get<ApiResponse<Concert>>(`/api/concerts/${id}`);
  return res.data.data;
};

export const getSeats = async (concertId: number): Promise<Seat[]> => {
  const res = await apiClient.get<ApiResponse<Seat[]>>(`/api/concerts/${concertId}/seats`);
  return res.data.data;
};

// Phase 4: Check traffic availability (returns 429 if queue needed)
export const checkAvailability = async (concertId: number): Promise<{ available: boolean }> => {
  // TODO: Phase 4 이후 실제 API 연동 — GET /api/concerts/:id/availability
  try {
    const res = await apiClient.get<ApiResponse<{ available: boolean }>>(
      `/api/concerts/${concertId}/availability`
    );
    return res.data.data;
  } catch {
    return { available: true };
  }
};
