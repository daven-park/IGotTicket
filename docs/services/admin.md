# Admin 서비스

## TypeScript 타입

```typescript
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
```

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| - | - | - | - |
