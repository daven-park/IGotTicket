import { apiClient } from './axios';
import type { ApiResponse } from '../types/common';
import type { BestRecord, GameMode, SiteId, VenueId } from '../features/practice/engine';

export interface PracticeScope {
  mode: GameMode;
  siteId: SiteId;
  venueId: VenueId | null;
}

export interface PracticeResultRequest<Mode extends GameMode | 'quick-click' = GameMode> extends Omit<PracticeScope, 'mode'> {
  mode: Mode;
  reachedRound: number;
  totalMs: number;
  submissionId?: string;
}

export interface PracticeResultResponse {
  id: number;
  bestUpdated: boolean;
  pointsGranted?: number;
  pointsStatus?: PracticePointsStatus['pointsStatus'];
}

export type PracticePointsStatus =
  | { pointsStatus: 'PENDING' }
  | { pointsStatus: 'SETTLED'; pointsGranted: number };

export type RankingPeriod = 'ALL' | 'DAILY' | 'WEEKLY' | 'WEEK_KST';
export interface RankingEntry {
  rank: number;
  nickname: string;
  reachedRound: number;
  totalMs: number;
}
export interface RankingResponse extends PracticeScope {
  period: RankingPeriod;
  generatedAt: string;
  items: RankingEntry[];
  me?: RankingEntry | null;
}
export type MyRecords = Record<string, BestRecord>;

export async function postResult(request: PracticeResultRequest<GameMode | 'quick-click'>): Promise<PracticeResultResponse> {
  const response = await apiClient.post<ApiResponse<PracticeResultResponse>>('/api/practice/results', request);
  return response.data.data;
}

export async function getPracticePointsStatus(resultId: number): Promise<PracticePointsStatus> {
  const response = await apiClient.get<ApiResponse<PracticePointsStatus>>('/api/practice/results', { params: { resultId } });
  return response.data.data;
}

export async function getRanking(mode: GameMode, siteId: SiteId, venueId?: VenueId, period: RankingPeriod = 'ALL'): Promise<RankingResponse> {
  const response = await apiClient.get<ApiResponse<RankingResponse>>('/api/practice/ranking', {
    params: { mode, siteId, venueId: mode === 'challenge' ? undefined : venueId, period },
  });
  return response.data.data;
}

export async function getMyRecords(): Promise<MyRecords> {
  const response = await apiClient.get<ApiResponse<MyRecords>>('/api/practice/records/me');
  return response.data.data;
}
