package com.ticketing.backend.domain.real.entity;

import com.ticketing.backend.domain.concert.entity.Seat;
import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Entity
@Table(name = "real_room_entries")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Getter
public class RealRoomEntry {

    @EmbeddedId
    private RealRoomEntryId id;

    @Column(nullable = false)
    private long clickMs;

    @Column(nullable = false)
    private int queuePosition;

    @Column(nullable = false)
    private int queueTotal;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "booked_seat_id")
    private Seat bookedSeat;

    private Instant bookedAt;

    public void recordBooking(Seat seat, Instant at) {
        if (bookedSeat == null) {
            bookedSeat = seat;
            bookedAt = at;
        }
    }
}
