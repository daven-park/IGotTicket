export interface QueueStats {
  serviceId: string;
  waitingCount: number;
  activeSessionCount: number;
  admitRatePerSecond: number;
  maxConcurrent: number;
  tokenTtlSeconds: number;
}

export interface QueueConfigUpdateRequest {
  maxConcurrent?: number;
  admitRatePerSecond?: number;
  tokenTtlSeconds?: number;
}
