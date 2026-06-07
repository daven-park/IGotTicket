import { apiClient } from './axios';
import { Concert, Seat, SeatPlan } from '../types/concert';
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

/** POST /api/concerts, PUT /api/concerts/:id 요청 바디 */
export interface ConcertFormData {
  title: string;
  artist: string;
  venue: string;
  concertDate: string;
  totalSeats: number;
  availableSeats: number;
  price: number;
  imageUrl?: string;
  status: Concert['status'];
  seatPlans: SeatPlan[];
}

export const createConcert = async (data: ConcertFormData): Promise<Concert> => {
  const res = await apiClient.post<ApiResponse<Concert>>('/api/concerts', data);
  return res.data.data;
};

export const updateConcert = async (id: number, data: ConcertFormData): Promise<Concert> => {
  const res = await apiClient.put<ApiResponse<Concert>>(`/api/concerts/${id}`, data);
  return res.data.data;
};

export const deleteConcert = async (id: number): Promise<void> => {
  await apiClient.delete(`/api/concerts/${id}`);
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
