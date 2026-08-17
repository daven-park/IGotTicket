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

export interface ConcertAvailability {
  queueRequired: boolean;
}

// Phase 4: 429 응답은 BookingRoom이 대기열 진입으로 분기할 수 있도록 그대로 전파한다.
export const checkAvailability = async (concertId: number): Promise<ConcertAvailability> => {
  const res = await apiClient.get<ApiResponse<ConcertAvailability>>(
    `/api/concerts/${concertId}/availability`
  );
  return res.data.data;
};
