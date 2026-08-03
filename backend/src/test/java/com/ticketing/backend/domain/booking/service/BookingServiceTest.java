package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.entity.Booking;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.service.SeatService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.BookingConflictException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class BookingServiceTest {

    @Mock
    private BookingRepository bookingRepository;

    @Mock
    private UserRepository userRepository;

    @Mock
    private SeatService seatService;

    @Mock
    private SeatReservationService seatReservationService;

    @InjectMocks
    private BookingService bookingService;

    @Test
    void createBookingConfirmsLockedSeatAndSavesBooking() {
        User user = createUser(1L);
        Concert concert = createConcert(1L, 12, 12, ConcertStatus.AVAILABLE);
        Seat seat = createSeat(1L, concert);
        Authentication authentication = authentication(user);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);

        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(userRepository.findById(1L)).thenReturn(Optional.of(user));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        when(bookingRepository.save(any(Booking.class))).thenAnswer(invocation -> invocation.getArgument(0));

        bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L));

        assertEquals(SeatStatus.SOLD, seat.getStatus());
        assertEquals(11, concert.getAvailableSeats());

        ArgumentCaptor<Booking> bookingCaptor = ArgumentCaptor.forClass(Booking.class);
        verify(bookingRepository).save(bookingCaptor.capture());
        Booking savedBooking = bookingCaptor.getValue();
        assertEquals(user, savedBooking.getUser());
        assertEquals(concert, savedBooking.getConcert());
        assertEquals(seat, savedBooking.getSeat());
        assertEquals(seat.getPrice(), savedBooking.getTotalPrice());
        verify(seatReservationService).confirm(reservation);
    }

    @Test
    void createBookingMapsUniqueSeatViolationToConflict() {
        User user = createUser(1L);
        Concert concert = createConcert(1L, 12, 12, ConcertStatus.AVAILABLE);
        Seat seat = createSeat(1L, concert);
        Authentication authentication = authentication(user);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);

        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(userRepository.findById(1L)).thenReturn(Optional.of(user));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        when(bookingRepository.save(any(Booking.class))).thenThrow(new DataIntegrityViolationException("duplicate seat"));

        assertThrows(
                BookingConflictException.class,
                () -> bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L))
        );
        verify(seatReservationService).confirm(reservation);
    }

    @Test
    void createBookingRejectsNonAvailableConcert() {
        User user = createUser(1L);
        Concert concert = createConcert(1L, 12, 12, ConcertStatus.SOLD_OUT);
        Seat seat = createSeat(1L, concert);
        Authentication authentication = authentication(user);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);

        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(userRepository.findById(1L)).thenReturn(Optional.of(user));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);

        assertThrows(
                BookingConflictException.class,
                () -> bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L))
        );
        verify(seatReservationService).confirm(reservation);
    }

    @Test
    void createBookingRejectsRedisReservationBeforeDatabaseLookup() {
        User user = createUser(1L);
        Authentication authentication = authentication(user);

        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(null);

        assertThrows(
                BookingConflictException.class,
                () -> bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L))
        );

        verifyNoInteractions(userRepository, seatService, bookingRepository);
    }

    @Test
    void createBookingReleasesPendingReservationWhenDatabasePreparationFails() {
        User user = createUser(1L);
        Authentication authentication = authentication(user);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);

        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(userRepository.findById(1L)).thenReturn(Optional.empty());

        assertThrows(
                jakarta.persistence.EntityNotFoundException.class,
                () -> bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L))
        );

        verify(seatReservationService).releasePending(reservation);
    }

    private SeatReservationService.Reservation reservation(Long seatId, Long userId) {
        return new SeatReservationService.Reservation(
                seatId, "PENDING:" + userId, "CONFIRMED:" + userId
        );
    }

    private Authentication authentication(User user) {
        AuthenticatedUser principal = AuthenticatedUser.from(user);
        return new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities());
    }

    private User createUser(Long id) {
        User user = User.builder()
                .email("user@test.com")
                .password("encoded-password")
                .name("테스트유저")
                .role(UserRole.USER)
                .build();
        ReflectionTestUtils.setField(user, "id", id);
        return user;
    }

    private Concert createConcert(Long id, int totalSeats, int availableSeats, ConcertStatus status) {
        Concert concert = Concert.builder()
                .title("IU Encore")
                .artist("IU")
                .venue("KSPO")
                .concertDate(LocalDateTime.of(2026, 8, 1, 19, 0))
                .totalSeats(totalSeats)
                .availableSeats(availableSeats)
                .price(150000)
                .status(status)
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
