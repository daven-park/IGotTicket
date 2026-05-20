import { apiClient } from './axios';
import { QueueEnterRequest, QueueEnterResponse, QueueStatus, QueueToken } from '../types/queue';
import { ApiResponse } from '../types/common';

export const enterQueue = async (data: QueueEnterRequest): Promise<QueueEnterResponse> => {
  const res = await apiClient.post<ApiResponse<QueueEnterResponse>>('/api/queue/enter', data);
  return res.data.data;
};

export const getQueueStatus = async (uuid: string): Promise<QueueStatus> => {
  const res = await apiClient.get<ApiResponse<QueueStatus>>(`/api/queue/status/${uuid}`);
  return res.data.data;
};

export const getQueueToken = async (uuid: string): Promise<QueueToken> => {
  const res = await apiClient.get<ApiResponse<QueueToken>>(`/api/queue/token/${uuid}`);
  return res.data.data;
};

export const exitQueue = async (uuid: string): Promise<void> => {
  await apiClient.post('/api/queue/exit', { uuid });
};
