package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.real.entity.RealRoom;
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
import java.util.function.Function;

@Service
public class RealRoomStateService {

    private final RealRoomRepository rooms;
    private final RealRoomEntryRepository entries;
    private final Clock clock;

    public RealRoomStateService(RealRoomRepository rooms, RealRoomEntryRepository entries,
                                @Qualifier("realClock") Clock clock) {
        this.rooms = rooms;
        this.entries = entries;
        this.clock = clock;
    }

    public void requireActiveRoom(Long concertId, Long userId) {
        RealRoom room = rooms.findByConcertIdAndUserId(concertId, userId).orElseThrow(this::roomNotFound);
        requireActive(room, clock.instant());
    }

    @Transactional
    public <T> T withOpenQueue(Long concertId, Long userId, Instant receivedAt, Function<RealRoom, T> action) {
        RealRoom room = lockActiveRoom(concertId, userId);
        if (receivedAt.isBefore(room.getOpenAt())) {
            throw new RealModeException(HttpStatus.CONFLICT, "TICKET_NOT_OPEN", "아직 티켓 예매가 시작되지 않았습니다.");
        }
        return action.apply(room);
    }

    public RealRoom lockActiveRoom(Long concertId, Long userId) {
        RealRoom room = rooms.findOwnedRoomForUpdate(concertId, userId).orElseThrow(this::roomNotFound);
        requireActive(room, clock.instant());
        return room;
    }

    public void recordQueueEntry(RealRoom room, long clickMs, long queuePosition, long queueTotal) {
        entries.insertFirstEntry(room.getId(), room.getUserId(), clickMs,
                Math.toIntExact(queuePosition), Math.toIntExact(queueTotal));
    }

    public void finishBooking(RealRoom room, Seat seat, Instant bookedAt) {
        var entry = entries.findById(new RealRoomEntryId(room.getId(), room.getUserId()))
                .orElseThrow(() -> new IllegalStateException("실전 대기열 진입 기록이 없습니다."));
        entry.recordBooking(seat, bookedAt);
        room.close();
    }

    @Transactional
    public boolean closeIfSoldOut(Long concertId, Long userId) {
        return rooms.closeIfSoldOut(concertId, userId) == 1;
    }

    private void requireActive(RealRoom room, Instant now) {
        if (room.statusAt(now) == RealRoomStatus.CLOSED) {
            throw new RealModeException(HttpStatus.GONE, "REAL_ROOM_CLOSED", "종료된 실전 방입니다.");
        }
    }

    private EntityNotFoundException roomNotFound() {
        return new EntityNotFoundException("실전 방을 찾을 수 없습니다.");
    }
}
