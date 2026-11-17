package com.ticketing.backend.domain.queue.model;

public enum QueueSessionStatus {
    WAITING,
    // 입장 권한이며 좌석 홀드 아님
    READY,
    EXPIRED
}
