# Queue 서비스 (Phase 4)

## TypeScript 타입

```typescript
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
```

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| - | - | - | - |
