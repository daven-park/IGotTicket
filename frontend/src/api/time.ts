import type { ApiResponse } from '../types/common';
import { apiClient } from './axios';

export async function getServerTime(): Promise<number> {
  const res = await apiClient.get<ApiResponse<{ serverEpochMs: number }>>('/api/time');
  return res.data.data.serverEpochMs;
}
