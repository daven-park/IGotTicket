package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.real.bot.PublicRoundOpened;
import com.ticketing.backend.domain.real.config.RealPublicProperties;
import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import lombok.RequiredArgsConstructor;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

@Service
@RequiredArgsConstructor
public class RealRoundLifecycle {

    public static final int TARGET_PARTICIPANTS = 10_000;
    private static final int SEATS = 500;
    private static final List<String> TEMPLATES = List.of("last-train", "new-year-orchestra", "wave-band");

    private final RealRoomRepository rooms;
    private final EntityManager entityManager;
    private final PointsService points;
    private final RealBetService bets;
    private final RealRoomEntryRepository entries;
    private final RealRoomService roomService;
    private final RealTemplateCatalog templates;
    private final RealPublicProperties settings;
    private final ApplicationEventPublisher events;

    @Transactional
    public void refresh(Instant now, Instant slot) {
        closeDuePublicRounds(now, true);
        for (long id : rooms.publicRoundsReadyToOpen(now)) {
            rooms.lockPublicRound(id).ifPresent(this::openIfWaiting);
        }
        if (rooms.existsBySlotStart(slot) || rooms.countUnclosedPublicRounds() >= 2
                || rooms.countPublicRoundsAtSlot(slot) >= 2) {
            return;
        }

        int index = (int) (rooms.countPublicRounds() % TEMPLATES.size());
        var template = templates.get(TEMPLATES.get(index));
        long seed = ThreadLocalRandom.current().nextLong();
        RealMission mission = RealMission.fromSeed(seed);
        var concert = roomService.createConcert(template, mission, SEATS);
        rooms.save(RealRoom.builder()
                .concertId(concert.id()).templateId(template.templateId())
                .seatCount(SEATS).waitMinutes(settings.leadMinutes()).seed(seed)
                .targetRound(mission.round()).targetZone(mission.targetZone()).fallbackZone(mission.fallbackZone())
                .createdAt(now).slotStart(slot).build());
    }

    @Transactional
    public void expire(Instant now) {
        closeDuePublicRounds(now, false);
    }

    private void closeDuePublicRounds(Instant now, boolean includeSoldOut) {
        var due = entityManager.createQuery("""
                SELECT room FROM RealRoom room
                WHERE room.mode = PUBLIC AND room.status <> CLOSED
                  AND (room.expiresAt <= :now OR (:includeSoldOut = true AND EXISTS (
                      SELECT 1 FROM Concert concert WHERE concert.id = room.concertId AND concert.availableSeats = 0
                  )))
                ORDER BY room.id
                """, RealRoom.class)
                .setParameter("now", now)
                .setParameter("includeSoldOut", includeSoldOut)
                .setLockMode(LockModeType.PESSIMISTIC_WRITE)
                .getResultList();
        for (RealRoom room : due) {
            closePublicRound(room, room.getExpiresAt().isBefore(now) ? room.getExpiresAt() : now);
        }
    }

    // The caller holds the round row lock used by join and booking.
    void closePublicRound(RealRoom room, Instant closedAt) {
        if (room.getStatus() != RealRoomStatus.CLOSED) {
            room.close(closedAt);
            points.grantPublicJoin(room.getId());
            bets.settleClosedRooms(List.of(room.getId()), closedAt);
        }
    }

    // The caller checks the time window and holds the row lock used by join.
    void openIfWaiting(RealRoom room) {
        if (room.getStatus() != RealRoomStatus.WAITING) {
            return;
        }
        int joined = entries.countParticipants(room.getId());
        int bots = Math.max(0, TARGET_PARTICIPANTS - joined);
        room.openPublicRound(joined, bots);
        if (bots > 0) {
            events.publishEvent(new PublicRoundOpened(room.getId(), room.getConcertId(), room.getSeatCount(),
                    bots, room.getSeed(), room.getOpenAt()));
        }
    }
}
