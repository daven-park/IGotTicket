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
    private final RealBetService bets;

    public RealRoomScheduler(RealRoomRepository rooms, @Qualifier("realClock") Clock clock, RealBetService bets) {
        this.rooms = rooms;
        this.clock = clock;
        this.bets = bets;
    }

    @Scheduled(fixedDelayString = "${real.scheduler-interval}", initialDelayString = "${real.scheduler-interval}")
    @Transactional
    public void refreshStatuses() {
        Instant now = clock.instant();
        bets.settleClosedRooms(rooms.closeExpired(now), now);
        rooms.openReady(now);
    }
}
