import { apiClient } from './axios';
import type { RealErrorCode, RealResult, RealRoom, RealRoomCreateRequest, RealTemplates } from '../types/real';

type RealResponse<T> = { success: true; data: T; message: null };
type RealErrorResponse = { success: false; data: null; message: string; code?: RealErrorCode };

export async function getRealTemplates(): Promise<RealTemplates> {
  const response = await apiClient.get<RealResponse<RealTemplates>>('/api/real/templates');
  return response.data.data;
}

export async function createRealRoom(request: RealRoomCreateRequest): Promise<RealRoom> {
  const response = await apiClient.post<RealResponse<RealRoom>>('/api/real/rooms', request);
  return response.data.data;
}

export async function getActiveRealRoom(): Promise<RealRoom | null> {
  const response = await apiClient.get<RealResponse<RealRoom>>('/api/real/rooms/active');
  return response.status === 204 ? null : response.data.data;
}

export async function getRealRoom(roomId: number): Promise<RealRoom> {
  const response = await apiClient.get<RealResponse<RealRoom>>(`/api/real/rooms/${roomId}`);
  return response.data.data;
}

export async function getRealResult(roomId: number): Promise<RealResult> {
  const response = await apiClient.get<RealResponse<RealResult>>(`/api/real/rooms/${roomId}/result`);
  return response.data.data;
}

export function getRealErrorCode(error: unknown): RealErrorCode | undefined {
  return (error as { response?: { data?: RealErrorResponse } } | null)?.response?.data?.code;
}
