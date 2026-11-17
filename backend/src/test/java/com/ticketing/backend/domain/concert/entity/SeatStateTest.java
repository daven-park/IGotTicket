package com.ticketing.backend.domain.concert.entity;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SeatStateTest {
    @Test
    void holdConfirmAndReleaseMaintainOwnerAndStatus() {
        Seat seat = seat();
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.AVAILABLE);
        seat.hold(5L);
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.HOLD);
        assertThat(seat.getHoldUserId()).isEqualTo(5L);
        assertThrows(IllegalStateException.class, () -> seat.hold(6L));
        assertThrows(IllegalStateException.class, seat::reserve);
        seat.confirm();
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.SOLD);
        assertThat(seat.getHoldUserId()).isNull();
        assertThrows(IllegalStateException.class, seat::confirm);
        seat.release();
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.AVAILABLE);
        assertThat(seat.getHoldUserId()).isNull();
    }

    @Test
    void reservedSeatRejectsReservationConfirmationAndHoldUntilReleased() {
        Seat seat = seat();
        seat.reserve();
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.RESERVED);
        assertThrows(IllegalStateException.class, seat::reserve);
        assertThrows(IllegalStateException.class, seat::confirm);
        assertThrows(IllegalStateException.class, () -> seat.hold(1L));
        seat.release();
        seat.confirm();
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.SOLD);
    }

    @Test
    void releasingHeldSeatClearsOwner() {
        Seat seat = seat();
        seat.hold(1L);
        seat.release();
        assertThat(seat.getStatus()).isEqualTo(SeatStatus.AVAILABLE);
        assertThat(seat.getHoldUserId()).isNull();
    }

    private Seat seat() {
        return Seat.builder().section("A").seatRow("1").seatNumber(1).grade(SeatGrade.VIP).price(10000).build();
    }
}
