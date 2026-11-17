package com.ticketing.backend.global.exception;

/** Fixed message only: session IDs and Redis results must not enter error logs. */
public class QueueEntryContendedException extends RuntimeException {
    public QueueEntryContendedException() {
        super("대기열 상태가 변경 중입니다. 잠시 후 다시 시도해주세요.");
    }
}
