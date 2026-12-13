import { apiClient } from './axios';
import type { ApiResponse } from '../types/common';
import type { MonthlyBetRanking, PointsSummary } from '../types/points';

export const POINTS_BALANCE_UPDATED = 'points-balance-updated';
export type PointsBalanceUpdate = CustomEvent<{ userId: number; balance: number }>;

export async function getMyPoints(): Promise<PointsSummary> {
  const response = await apiClient.get<ApiResponse<PointsSummary>>('/api/points/me');
  return response.data.data;
}

export async function getMonthlyBetRanking(): Promise<MonthlyBetRanking | null> {
  try {
    const response = await apiClient.get<ApiResponse<MonthlyBetRanking>>('/api/points/bets/monthly?limit=5');
    return response.data.data;
  } catch (error) {
    if ((error as { response?: { status?: number } } | null)?.response?.status === 404) return null;
    throw error;
  }
}
