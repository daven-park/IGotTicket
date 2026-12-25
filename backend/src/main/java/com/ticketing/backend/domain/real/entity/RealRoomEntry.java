package com.ticketing.backend.domain.real.entity;

import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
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

    private Long clickMs;

    private Integer queuePosition;

    private Integer queueTotal;

    private Long estimatedQueueWaitSeconds;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "booked_seat_id")
    private Seat bookedSeat;

    @Enumerated(EnumType.STRING)
    @Column(length = 10)
    private SeatGrade bookedSeatGrade;

    @Column(length = 10)
    private String bookedSeatSection;

    @Column(length = 10)
    private String bookedSeatRow;

    private Integer bookedSeatNumber;

    private Instant bookedAt;

    private Instant soldOutAt;

    public void recordBooking(Seat seat, Instant at) {
        if (bookedAt == null) {
            bookedSeat = seat;
            bookedAt = at;
        }
    }
}
