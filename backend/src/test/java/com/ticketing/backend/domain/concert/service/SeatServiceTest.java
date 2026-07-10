package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.global.exception.BookingConflictException;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class SeatServiceTest {

    @Mock
    private SeatRepository seatRepository;

    @InjectMocks
    private SeatService seatService;

    @Test
    void lockAvailableSeatReturnsSeatWhenSeatIsAvailableAndBelongsToConcert() {
        Concert concert = createConcert(1L);
        Seat seat = createSeat(10L, concert);
        when(seatRepository.findByIdForUpdate(10L)).thenReturn(Optional.of(seat));

        Seat lockedSeat = seatService.lockAvailableSeat(1L, 10L);

        assertSame(seat, lockedSeat);
    }

    @Test
    void lockAvailableSeatThrowsNotFoundWhenSeatDoesNotExist() {
        when(seatRepository.findByIdForUpdate(10L)).thenReturn(Optional.empty());

        assertThrows(EntityNotFoundException.class, () -> seatService.lockAvailableSeat(1L, 10L));
    }

    @Test
    void lockAvailableSeatThrowsWhenSeatBelongsToDifferentConcert() {
        Concert concert = createConcert(2L);
        Seat seat = createSeat(10L, concert);
        when(seatRepository.findByIdForUpdate(10L)).thenReturn(Optional.of(seat));

        IllegalArgumentException exception = assertThrows(
                IllegalArgumentException.class,
                () -> seatService.lockAvailableSeat(1L, 10L)
        );

        assertEquals("선택한 좌석이 해당 콘서트에 속하지 않습니다.", exception.getMessage());
    }

    @Test
    void lockAvailableSeatThrowsConflictWhenSeatIsAlreadySold() {
        Concert concert = createConcert(1L);
        Seat seat = createSeat(10L, concert);
        seat.confirm();
        when(seatRepository.findByIdForUpdate(10L)).thenReturn(Optional.of(seat));

        assertThrows(BookingConflictException.class, () -> seatService.lockAvailableSeat(1L, 10L));
    }

    private Concert createConcert(Long id) {
        Concert concert = Concert.builder()
                .title("IU Encore")
                .artist("IU")
                .venue("KSPO")
                .concertDate(LocalDateTime.of(2026, 8, 1, 19, 0))
                .totalSeats(10)
                .availableSeats(10)
                .price(150000)
                .status(ConcertStatus.AVAILABLE)
                .build();
        ReflectionTestUtils.setField(concert, "id", id);
        return concert;
    }

    private Seat createSeat(Long id, Concert concert) {
        Seat seat = Seat.builder()
                .concert(concert)
                .section("A")
                .seatRow("1")
                .seatNumber(1)
                .grade(SeatGrade.VIP)
                .price(150000)
                .build();
        ReflectionTestUtils.setField(seat, "id", id);
        return seat;
    }
}
