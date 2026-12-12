package com.ticketing.backend.domain.real.entity;

import com.ticketing.backend.domain.concert.entity.Seat;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

class RealRoomEntryTest {

    @Test
    @DisplayName("Recording another booking preserves the first result seat and time")
    void recordBooking_twice_keepsFirstResult() {
        var entry = new RealRoomEntry();
        Seat firstSeat = mock(Seat.class);
        Instant firstTime = Instant.parse("2026-12-12T00:00:00Z");

        entry.recordBooking(firstSeat, firstTime);
        entry.recordBooking(mock(Seat.class), firstTime.plusSeconds(1));

        assertThat(entry.getBookedSeat()).isSameAs(firstSeat);
        assertThat(entry.getBookedAt()).isEqualTo(firstTime);
    }
}
