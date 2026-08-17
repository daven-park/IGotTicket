export interface QueueEnterRequest {
  concertId: number;
  clientId: string;
}

export interface QueueEnterResponse {
  uuid: string;
  position: number | null;
  totalWaiting: number | null;
  estimatedWaitSeconds: number | null;
  status: 'WAITING' | 'READY' | 'EXPIRED';
  reused: boolean;
  owner: boolean;
  ownerClientId: string;
}

export interface QueueStatus {
  uuid: string;
  position: number | null;
  totalWaiting: number | null;
  estimatedWaitSeconds: number | null;
  status: 'WAITING' | 'READY' | 'EXPIRED';
}

export interface QueueToken {
  token: string;
  concertId: number;
  expiresAt: string;
}

export interface QueueReplaceRequest {
  uuid: string;
  concertId: number;
  clientId: string;
}

export interface QueueTakeoverRequest {
  uuid: string;
  clientId: string;
}
