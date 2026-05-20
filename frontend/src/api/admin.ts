import { apiClient } from './axios';
import { QueueStats, QueueConfigUpdateRequest } from '../types/admin';
import { ApiResponse } from '../types/common';

export const getQueueStats = async (): Promise<QueueStats> => {
  const res = await apiClient.get<ApiResponse<QueueStats>>('/api/admin/queue/stats');
  return res.data.data;
};

export const updateQueueConfig = async (data: QueueConfigUpdateRequest): Promise<QueueStats> => {
  const res = await apiClient.put<ApiResponse<QueueStats>>('/api/admin/queue/config', data);
  return res.data.data;
};

export const flushQueue = async (): Promise<void> => {
  await apiClient.delete('/api/admin/queue/flush');
};
