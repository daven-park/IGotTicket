import { apiClient } from './axios';
import type { ApiResponse } from '../types/common';
import type { PointsSummary } from '../types/points';

export const POINTS_BALANCE_UPDATED = 'points-balance-updated';
export type PointsBalanceUpdate = CustomEvent<{ userId: number; balance: number }>;

export async function getMyPoints(): Promise<PointsSummary> {
  const response = await apiClient.get<ApiResponse<PointsSummary>>('/api/points/me');
  return response.data.data;
}
