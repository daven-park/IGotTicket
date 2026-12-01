import { apiClient } from './axios';
import { AxiosError } from 'axios';
import {
  QueueEnterRequest,
  QueueEnterResponse,
  QueueReplaceRequest,
  QueueStatus,
  QueueTakeoverRequest,
  QueueToken,
} from '../types/queue';
import { ApiResponse } from '../types/common';

export const enterQueue = async (
  data: QueueEnterRequest,
  options?: { signal: AbortSignal; retry: false },
): Promise<QueueEnterResponse> => {
  // Queue enter is idempotent per user/concert. Reusing the same clientId lets
  // Redis return the existing session if the first request committed but its
  // response was lost during a transient overload.
  const retryDelaysMs = [200, 500];

  for (let attempt = 0; attempt <= retryDelaysMs.length; attempt += 1) {
    try {
      const res = options
        ? await apiClient.post<ApiResponse<QueueEnterResponse>>('/api/queue/enter', data, { signal: options.signal })
        : await apiClient.post<ApiResponse<QueueEnterResponse>>('/api/queue/enter', data);
      return res.data.data;
    } catch (error) {
      if (options?.retry === false || !isTransientQueueEnterFailure(error) || attempt === retryDelaysMs.length) {
        throw error;
      }
      await delay(retryDelaysMs[attempt]);
    }
  }

  throw new Error('Queue entry retry attempts were exhausted.');
};

const isTransientQueueEnterFailure = (error: unknown): boolean => {
  const axiosError = error as AxiosError;
  // No response covers a browser/network timeout. 503 is the server's explicit
  // transient datastore signal; 500 remains retryable during a rolling deploy
  // until every backend instance returns the newer 503 response.
  return !axiosError.response
    || axiosError.response.status === 500
    || axiosError.response.status === 503;
};

const delay = (milliseconds: number): Promise<void> => new Promise((resolve) => {
  window.setTimeout(resolve, milliseconds);
});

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
