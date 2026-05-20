export interface QueueEnterRequest {
  concertId: number;
}

export interface QueueEnterResponse {
  uuid: string;
  position: number;
  totalWaiting: number;
  estimatedWaitSeconds: number;
}

export interface QueueStatus {
  uuid: string;
  position: number;
  totalWaiting: number;
  estimatedWaitSeconds: number;
  status: 'WAITING' | 'READY' | 'EXPIRED';
}

export interface QueueToken {
  token: string;
  concertId: number;
  expiresAt: string;
}
