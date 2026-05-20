import { apiClient } from './axios';
import { Booking, BookingRequest } from '../types/booking';
import { ApiResponse } from '../types/common';

export const createBooking = async (
  data: BookingRequest,
  queueToken?: string
): Promise<Booking> => {
  const headers: Record<string, string> = {};
  if (queueToken) {
    // Phase 4~: X-Queue-Token 헤더 포함
    headers['X-Queue-Token'] = queueToken;
  }
  const res = await apiClient.post<ApiResponse<Booking>>('/api/bookings', data, { headers });
  return res.data.data;
};

export const getMyBookings = async (): Promise<Booking[]> => {
  const res = await apiClient.get<ApiResponse<Booking[]>>('/api/bookings/me');
  return res.data.data;
};

export const cancelBooking = async (id: number): Promise<void> => {
  await apiClient.delete(`/api/bookings/${id}`);
};
