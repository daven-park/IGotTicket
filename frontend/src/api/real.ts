import { apiClient } from './axios';
import type {
  RealBet, RealBetRequest, RealErrorCode, RealPublicDetail, RealPublicResult, RealPublicRound, RealResult, RealRoom,
  RealRoomCreateRequest, RealRoundRanking, RealTemplates,
} from '../types/real';

type RealResponse<T> = { success: true; data: T; message: null };
type RealErrorResponse = { success: false; data: null; message: string; code?: RealErrorCode };
export type RealResultWithPoints = (RealResult | RealPublicResult) & {
  pointsGranted?: number;
  pointsBySource?: Record<'REAL_PERSONAL' | 'REAL_PUBLIC_SUCCESS' | 'REAL_PUBLIC_JOIN', number>;
};
type RealResultResponse = RealResultWithPoints & { pointsGranted: number };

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

export async function getRealRoom(roomId: number): Promise<RealRoom | RealPublicDetail> {
  const response = await apiClient.get<RealResponse<RealRoom | RealPublicDetail>>(`/api/real/rooms/${roomId}`);
  return response.data.data;
}

export async function getRealResult(roomId: number): Promise<RealResultWithPoints> {
  const response = await apiClient.get<RealResponse<RealResultResponse>>(`/api/real/rooms/${roomId}/result`);
  return response.data.data;
}

export async function getMyRealBet(roomId: number): Promise<RealBet | null | undefined> {
  try {
    const response = await apiClient.get<RealResponse<RealBet>>(`/api/real/rooms/${roomId}/bet`);
    return response.status === 204 ? null : response.data.data;
  } catch (error) {
    if (getRealErrorStatus(error) === 404) return undefined;
    throw error;
  }
}

export async function placeRealBet(roomId: number, request: RealBetRequest): Promise<RealBet> {
  const response = await apiClient.post<RealResponse<RealBet>>(`/api/real/rooms/${roomId}/bet`, request);
  return response.data.data;
}

async function getOptionalRoundData<T>(path: string): Promise<T | null> {
  try {
    const response = await apiClient.get<RealResponse<T>>(path);
    return response.status === 204 ? null : response.data.data;
  } catch (error) {
    if (getRealErrorStatus(error) === 404) return null;
    throw error;
  }
}

export function getNextRealRound(): Promise<RealPublicRound | null> {
  return getOptionalRoundData('/api/real/rounds/next');
}

export async function joinRealRound(roundId: number): Promise<RealPublicRound> {
  const response = await apiClient.post<RealResponse<RealPublicRound>>(`/api/real/rounds/${roundId}/join`);
  return response.data.data;
}

export async function getRealRoundRanking(roundId: number): Promise<RealRoundRanking> {
  const response = await apiClient.get<RealResponse<RealRoundRanking>>(`/api/real/rounds/${roundId}/ranking?limit=5`);
  return response.data.data;
}

export function getLastRealRoundRanking(): Promise<RealRoundRanking | null> {
  return getOptionalRoundData('/api/real/rounds/last/ranking?limit=5');
}

export function getRealErrorCode(error: unknown): RealErrorCode | undefined {
  return (error as { response?: { data?: RealErrorResponse } } | null)?.response?.data?.code;
}

export function getRealErrorStatus(error: unknown): number | undefined {
  return (error as { response?: { status?: number } } | null)?.response?.status;
}
