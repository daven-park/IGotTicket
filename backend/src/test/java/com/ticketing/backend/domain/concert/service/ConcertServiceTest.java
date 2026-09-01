package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.global.exception.ConcertUpdateNotAllowedException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ConcertServiceTest {

    @Mock
    private BookingRepository bookingRepository;

    @Mock
    private ConcertRepository concertRepository;

    @Mock
    private SeatRepository seatRepository;

    @InjectMocks
    private ConcertService concertService;

    @Test
    void createConcertDerivesSeatCountsAndGeneratesNumericRows() {
        ConcertCreateRequest request = new ConcertCreateRequest(
                "IU Encore",
                "IU",
                "KSPO",
                LocalDateTime.of(2026, 8, 1, 19, 0),
                150000,
                null,
                ConcertStatus.AVAILABLE,
                List.of(new SeatPlanRequest("vip", SeatGrade.VIP, 150000, 11, 5))
        );

        when(concertRepository.save(any(Concert.class))).thenAnswer(invocation -> invocation.getArgument(0));

        concertService.createConcert(request);

        ArgumentCaptor<Concert> concertCaptor = ArgumentCaptor.forClass(Concert.class);
        verify(concertRepository).save(concertCaptor.capture());
        Concert savedConcert = concertCaptor.getValue();

        assertEquals(11, savedConcert.getTotalSeats());
        assertEquals(11, savedConcert.getAvailableSeats());
        assertEquals(11, savedConcert.getSeats().size());

        Seat firstSeat = savedConcert.getSeats().get(0);
        Seat sixthSeat = savedConcert.getSeats().get(5);
        Seat lastSeat = savedConcert.getSeats().get(10);

        assertEquals("VIP", firstSeat.getSection());
        assertEquals("1", firstSeat.getSeatRow());
        assertEquals(1, firstSeat.getSeatNumber());
        assertEquals("2", sixthSeat.getSeatRow());
        assertEquals(1, sixthSeat.getSeatNumber());
        assertEquals("3", lastSeat.getSeatRow());
        assertEquals(1, lastSeat.getSeatNumber());
    }

    @Test
    void createConcertRejectsDuplicateSectionsIgnoringCase() {
        ConcertCreateRequest request = new ConcertCreateRequest(
                "IU Encore",
                "IU",
                "KSPO",
                LocalDateTime.of(2026, 8, 1, 19, 0),
                150000,
                null,
                ConcertStatus.AVAILABLE,
                List.of(
                        new SeatPlanRequest("A", SeatGrade.VIP, 150000, 10, 5),
                        new SeatPlanRequest("a", SeatGrade.R, 120000, 10, 5)
                )
        );

        IllegalArgumentException exception = assertThrows(
                IllegalArgumentException.class,
                () -> concertService.createConcert(request)
        );

        assertEquals("section 값은 중복될 수 없습니다. section=a", exception.getMessage());
    }

    @Test
    void createConcertRejectsManuallySelectedSoldOutStatus() {
        ConcertCreateRequest request = new ConcertCreateRequest(
                "IU Encore",
                "IU",
                "KSPO",
                LocalDateTime.of(2026, 8, 1, 19, 0),
                150000,
                null,
                ConcertStatus.SOLD_OUT,
                List.of(new SeatPlanRequest("A", SeatGrade.VIP, 150000, 10, 5))
        );

        IllegalArgumentException exception = assertThrows(
                IllegalArgumentException.class,
                () -> concertService.createConcert(request)
        );

        assertEquals("SOLD_OUT 상태는 잔여 좌석이 0이 될 때 서버에서 자동 설정됩니다.", exception.getMessage());
    }

    @Test
    void updateConcertThrowsConflictWhenBookingsExist() {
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
        ReflectionTestUtils.setField(concert, "id", 1L);

        ConcertUpdateRequest request = new ConcertUpdateRequest(
                "IU Encore",
                "IU",
                "KSPO",
                LocalDateTime.of(2026, 8, 2, 19, 0),
                150000,
                null,
                ConcertStatus.AVAILABLE,
                List.of(new SeatPlanRequest("A", SeatGrade.VIP, 150000, 10, 5))
        );

        when(concertRepository.findById(1L)).thenReturn(Optional.of(concert));
        when(bookingRepository.existsByConcertId(1L)).thenReturn(true);

        ConcertUpdateNotAllowedException exception = assertThrows(
                ConcertUpdateNotAllowedException.class,
                () -> concertService.updateConcert(1L, request)
        );

        assertEquals("예매 이력이 있는 콘서트는 좌석 구성을 변경할 수 없습니다.", exception.getMessage());
    }
}
