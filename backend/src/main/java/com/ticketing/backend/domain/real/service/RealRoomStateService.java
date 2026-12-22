package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.real.config.RealPublicProperties;
import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomEntry;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;

@Service
public class RealRoomStateService {

    private final RealRoomRepository rooms;
    private final RealRoomEntryRepository entries;
    private final RealPublicProperties settings;
    private final RealRoundLifecycle lifecycle;
    private final PointsService points;
    private final RealBetService bets;
    private final Clock clock;

    public RealRoomStateService(RealRoomRepository rooms, RealRoomEntryRepository entries, RealPublicProperties settings,
                                RealRoundLifecycle lifecycle, PointsService points, RealBetService bets,
                                @Qualifier("realClock") Clock clock) {
        this.rooms = rooms;
        this.entries = entries;
        this.settings = settings;
        this.lifecycle = lifecycle;
        this.points = points;
        this.bets = bets;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public void requireActiveRoom(Long concertId, Long userId) {
        RealRoom room = rooms.findByConcertIdAndUserId(concertId, userId)
                .or(() -> {
                    if (!settings.enabled()) {
                        return Optional.empty();
                    }
                    return rooms.findByConcertId(concertId).filter(RealRoom::isPublic)
                            .filter(candidate -> isParticipant(candidate, userId));
                })
                .orElseThrow(this::roomNotFound);
        Instant now = clock.instant();
        requireActive(room, now);
        if (room.isPublic()) {
            requireNotSecured(room, userId);
            requireOpened(room, now);
        }
    }

    @Transactional
    public <T> T withOpenQueue(Long concertId, Long userId, Instant receivedAt, Function<RealRoom, T> action) {
        RealRoom room = lockAccessibleRoom(concertId, userId);
        requireActive(room, clock.instant());
        requireOpened(room, receivedAt);
        if (room.isPublic()) {
            requireActive(room, receivedAt);
            lifecycle.openIfWaiting(room);
        }
        return action.apply(room);
    }

    public RealRoom lockActiveRoom(Long concertId, Long userId) {
        RealRoom room = lockAccessibleRoom(concertId, userId);
        Instant now = clock.instant();
        requireActive(room, now);
        if (room.isPublic()) {
            requireNotSecured(room, userId);
            requireOpened(room, now);
            lifecycle.openIfWaiting(room);
        }
        return room;
    }

    public void recordQueueEntry(RealRoom room, Long userId, long clickMs, long queuePosition, long queueTotal,
                                 Long estimatedQueueWaitSeconds) {
        if (room.isPublic()) {
            entries.recordFirstPublicEntry(room.getId(), userId, clickMs, Math.toIntExact(queuePosition),
                    room.getRealCount() + room.getBotCount(), estimatedQueueWaitSeconds);
        } else {
            entries.insertFirstEntry(room.getId(), room.getUserId(), clickMs,
                    Math.toIntExact(queuePosition), Math.toIntExact(queueTotal), estimatedQueueWaitSeconds);
        }
    }

    public void finishBooking(RealRoom room, Long userId, Seat seat, Instant bookedAt) {
        var entry = entries.findById(new RealRoomEntryId(room.getId(), userId))
                .orElseThrow(() -> new IllegalStateException("실전 대기열 진입 기록이 없습니다."));
        if (entry.getBookedAt() != null) {
            return;
        }
        entry.recordBooking(seat, bookedAt);
        if (!room.isPublic()) {
            points.grantPersonalSuccess(room.getUserId(), room.getId(), entry.getQueuePosition(),
                    room.getBotCount(), room.getSeatCount());
            bets.settleBooking(room, userId, entry.getQueuePosition(), bookedAt);
            room.close(bookedAt);
            bets.settleClosedRooms(List.of(room.getId()), bookedAt);
        } else {
            points.grantPublicSuccess(userId, room.getId(), entry.getQueuePosition(),
                    RealRoundLifecycle.TARGET_PARTICIPANTS);
            bets.settleBooking(room, userId, entry.getQueuePosition(), bookedAt);
            if (seat.getConcert().getAvailableSeats() == 0) {
                lifecycle.closePublicRound(room, bookedAt);
            }
        }
    }

    @Transactional
    public boolean closeIfSoldOut(Long concertId, Long userId) {
        Optional<RealRoom> publicRoom = settings.enabled()
                ? rooms.lockJoinedPublicRound(concertId, userId) : Optional.empty();
        if (publicRoom.isEmpty()) {
            Instant now = clock.instant();
            var closedRooms = rooms.closeIfSoldOut(concertId, userId, now);
            bets.settleClosedRooms(closedRooms, now);
            return !closedRooms.isEmpty();
        }
        RealRoom room = publicRoom.get();
        if (!rooms.isSoldOut(concertId)) {
            return false;
        }
        Instant now = clock.instant();
        entries.recordSoldOut(room.getId(), userId, now);
        lifecycle.closePublicRound(room, now);
        return true;
    }

    private RealRoom lockAccessibleRoom(Long concertId, Long userId) {
        return rooms.findOwnedRoomForUpdate(concertId, userId)
                .or(() -> {
                    if (!settings.enabled()) {
                        return Optional.empty();
                    }
                    return rooms.lockJoinedPublicRound(concertId, userId);
                })
                .orElseThrow(this::roomNotFound);
    }

    private boolean isParticipant(RealRoom room, Long userId) {
        return entries.existsById(new RealRoomEntryId(room.getId(), userId));
    }

    private void requireNotSecured(RealRoom room, Long userId) {
        if (entries.findById(new RealRoomEntryId(room.getId(), userId))
                .map(RealRoomEntry::getBookedAt).isPresent()) {
            throw new RealModeException(HttpStatus.CONFLICT, "REAL_ALREADY_SECURED", "이미 좌석을 확보했습니다.");
        }
    }

    private void requireOpened(RealRoom room, Instant now) {
        if (now.isBefore(room.getOpenAt())) {
            throw new RealModeException(HttpStatus.CONFLICT, "TICKET_NOT_OPEN", "아직 티켓 예매가 시작되지 않았습니다.");
        }
    }

    private void requireActive(RealRoom room, Instant now) {
        if (room.statusAt(now) == RealRoomStatus.CLOSED) {
            throw closedRoom();
        }
    }

    static RealModeException closedRoom() {
        return new RealModeException(HttpStatus.GONE, "REAL_ROOM_CLOSED", "종료된 실전 방입니다.");
    }

    private EntityNotFoundException roomNotFound() {
        return new EntityNotFoundException("실전 방을 찾을 수 없습니다.");
    }
}
