import { apiClient } from './axios';
import {
  QueueEnterRequest,
  QueueEnterResponse,
  QueueReplaceRequest,
  QueueStatus,
  QueueTakeoverRequest,
  QueueToken,
} from '../types/queue';
import { ApiResponse } from '../types/common';

export const enterQueue = async (data: QueueEnterRequest): Promise<QueueEnterResponse> => {
  const res = await apiClient.post<ApiResponse<QueueEnterResponse>>('/api/queue/enter', data);
  return res.data.data;
};

export const getQueueStatus = async (uuid: string): Promise<QueueStatus> => {
  const res = await apiClient.get<ApiResponse<QueueStatus>>(`/api/queue/status/${uuid}/snapshot`);
  return res.data.data;
};

export const getQueueToken = async (uuid: string, clientId: string): Promise<QueueToken> => {
  const res = await apiClient.get<ApiResponse<QueueToken>>(`/api/queue/token/${uuid}`, {
    headers: { 'X-Queue-Client-Id': clientId },
  });
  return res.data.data;
};

export const exitQueue = async (uuid: string): Promise<void> => {
  await apiClient.post('/api/queue/exit', { uuid });
};

export const replaceQueue = async (data: QueueReplaceRequest): Promise<QueueEnterResponse> => {
  const res = await apiClient.post<ApiResponse<QueueEnterResponse>>('/api/queue/replace', data);
  return res.data.data;
};

export const takeOverQueue = async (data: QueueTakeoverRequest): Promise<QueueEnterResponse> => {
  const res = await apiClient.post<ApiResponse<QueueEnterResponse>>('/api/queue/takeover', data);
  return res.data.data;
};
