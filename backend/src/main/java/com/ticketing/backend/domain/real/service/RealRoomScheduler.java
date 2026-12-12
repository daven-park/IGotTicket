package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Instant;

@Component
public class RealRoomScheduler {

    private final RealRoomRepository rooms;
    private final Clock clock;

    public RealRoomScheduler(RealRoomRepository rooms, @Qualifier("realClock") Clock clock) {
        this.rooms = rooms;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString = "${real.scheduler-interval}", initialDelayString = "${real.scheduler-interval}")
    @Transactional
    public void refreshStatuses() {
        Instant now = clock.instant();
        rooms.closeExpired(now);
        rooms.openReady(now);
    }
}
