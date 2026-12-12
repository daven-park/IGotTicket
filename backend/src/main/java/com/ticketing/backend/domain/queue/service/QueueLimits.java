package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class QueueLimits {

    private static final int DEFAULT_REAL_LIMIT = 200;

    private final QueueProperties global;
    private final int realMaxConcurrent;
    private final int realAdmitRate;

    public QueueLimits(
            QueueProperties global,
            @Value("${real.max-concurrent:200}") int realMaxConcurrent,
            @Value("${real.admit-rate-per-second:200}") int realAdmitRate
    ) {
        if (realMaxConcurrent < 1 || realAdmitRate < 1) {
            throw new IllegalArgumentException("REAL queue limits must be positive");
        }
        this.global = global;
        this.realMaxConcurrent = realMaxConcurrent;
        this.realAdmitRate = realAdmitRate;
    }

    public static QueueLimits defaults(QueueProperties global) {
        return new QueueLimits(global, DEFAULT_REAL_LIMIT, DEFAULT_REAL_LIMIT);
    }

    public int maxConcurrent(ConcertKind kind) {
        return kind == ConcertKind.REAL ? realMaxConcurrent : global.maxConcurrent();
    }

    public int admitRate(ConcertKind kind) {
        return kind == ConcertKind.REAL ? realAdmitRate : global.admitRatePerSecond();
    }

    public long estimatedWaitSeconds(ConcertKind kind, long position) {
        int rate = admitRate(kind);
        return (position + rate - 1) / rate;
    }
}
