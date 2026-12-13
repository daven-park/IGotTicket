import { apiClient } from './axios';
import type { ApiResponse } from '../types/common';
import type { PetCollectResult, PetItemId, PetPurchaseResult, PetSpecies, PetState } from '../types/pet';

export async function getPet(): Promise<PetState> {
  const response = await apiClient.get<ApiResponse<PetState>>('/api/pet');
  return response.data.data;
}

export async function adoptPet(species: PetSpecies): Promise<PetState> {
  const response = await apiClient.post<ApiResponse<PetState>>('/api/pet/adopt', { species });
  return response.data.data;
}

export async function buyPetItem(itemId: PetItemId, requestId: string): Promise<PetPurchaseResult> {
  const response = await apiClient.post<ApiResponse<PetPurchaseResult>>('/api/pet/feed', { itemId, requestId });
  return response.data.data;
}

export async function collectPetRewards(): Promise<PetCollectResult> {
  const response = await apiClient.post<ApiResponse<PetCollectResult>>('/api/pet/collect', {});
  return response.data.data;
}
