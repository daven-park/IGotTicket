package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.entity.Booking;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.service.SeatService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;
import java.time.LocalDateTime;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import com.ticketing.backend.global.exception.BookingConflictException;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.dao.DataIntegrityViolationException;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class BookingPersistenceServiceTest {

    @Mock private BookingRepository bookingRepository;
    @Mock private UserRepository userRepository;
    @Mock private SeatService seatService;
    @Mock private ConcertRepository concertRepository;
    @Mock private EntityManager entityManager;
    @InjectMocks private BookingPersistenceService bookingPersistenceService;

    @Test
    void createBookingConfirmsLockedSeatAndSavesBooking() {
        User user = user(1L);
        Concert concert = concert(1L);
        Seat seat = seat(1L, concert);
        when(userRepository.findById(1L)).thenReturn(Optional.of(user));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        when(concertRepository.decreaseAvailableSeats(1L)).thenReturn(1);
        when(bookingRepository.save(any(Booking.class))).thenAnswer(invocation -> invocation.getArgument(0));

        bookingPersistenceService.createBooking(1L, new BookingCreateRequest(1L, 1L));

        assertEquals(SeatStatus.SOLD, seat.getStatus());
        verify(concertRepository).decreaseAvailableSeats(1L);
        verify(entityManager).refresh(concert);
        ArgumentCaptor<Booking> captor = ArgumentCaptor.forClass(Booking.class);
        verify(bookingRepository).save(captor.capture());
        assertEquals(user, captor.getValue().getUser());
        assertEquals(seat, captor.getValue().getSeat());
    }

    @Test
    void missingUserDoesNotLockSeat() {
        when(userRepository.findById(99L)).thenReturn(Optional.empty());
        assertThrows(EntityNotFoundException.class,
                () -> bookingPersistenceService.createBooking(99L, new BookingCreateRequest(1L, 1L)));
        org.mockito.Mockito.verifyNoInteractions(seatService, bookingRepository, concertRepository);
    }

    @Test
    void unbookableConcertDoesNotSellSeatOrChangeInventory() {
        User user = user(1L);
        Concert ended = concert(1L);
        ReflectionTestUtils.setField(ended, "status", ConcertStatus.ENDED);
        Seat seat = seat(1L, ended);
        when(userRepository.findById(1L)).thenReturn(Optional.of(user));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        assertThrows(BookingConflictException.class,
                () -> bookingPersistenceService.createBooking(1L, new BookingCreateRequest(1L, 1L)));
        assertEquals(SeatStatus.AVAILABLE, seat.getStatus());
        org.mockito.Mockito.verifyNoInteractions(concertRepository, bookingRepository);
    }

    @Test
    void unavailableSeatReturnedByDependencyIsRejected() {
        Seat seat = seat(1L, concert(1L));
        seat.confirm();
        when(userRepository.findById(1L)).thenReturn(Optional.of(user(1L)));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        assertThrows(BookingConflictException.class,
                () -> bookingPersistenceService.createBooking(1L, new BookingCreateRequest(1L, 1L)));
        org.mockito.Mockito.verifyNoInteractions(concertRepository, bookingRepository);
    }

    @Test
    void inventoryUpdateFailureDoesNotSaveBooking() {
        Seat seat = seat(1L, concert(1L));
        when(userRepository.findById(1L)).thenReturn(Optional.of(user(1L)));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        when(concertRepository.decreaseAvailableSeats(1L)).thenReturn(0);
        assertThrows(BookingConflictException.class,
                () -> bookingPersistenceService.createBooking(1L, new BookingCreateRequest(1L, 1L)));
        verify(bookingRepository, never()).save(any());
        org.mockito.Mockito.verifyNoInteractions(entityManager);
    }

    @Test
    void databaseUniquenessFailureIsTranslatedToBookingConflict() {
        Seat seat = seat(1L, concert(1L));
        when(userRepository.findById(1L)).thenReturn(Optional.of(user(1L)));
        when(seatService.lockAvailableSeat(1L, 1L)).thenReturn(seat);
        when(concertRepository.decreaseAvailableSeats(1L)).thenReturn(1);
        when(bookingRepository.save(any())).thenThrow(new DataIntegrityViolationException("duplicate"));
        assertThrows(BookingConflictException.class,
                () -> bookingPersistenceService.createBooking(1L, new BookingCreateRequest(1L, 1L)));
    }

    private User user(Long id) {
        User user = User.builder().email("user@test.com").password("encoded-password")
                .name("테스트유저").role(UserRole.USER).build();
        ReflectionTestUtils.setField(user, "id", id);
        return user;
    }

    private Concert concert(Long id) {
        Concert concert = Concert.builder().title("IU Encore").artist("IU").venue("KSPO")
                .concertDate(LocalDateTime.of(2026, 8, 1, 19, 0)).totalSeats(12).availableSeats(12)
                .price(150000).status(ConcertStatus.AVAILABLE).build();
        ReflectionTestUtils.setField(concert, "id", id);
        return concert;
    }

    private Seat seat(Long id, Concert concert) {
        Seat seat = Seat.builder().concert(concert).section("A").seatRow("1").seatNumber(1)
                .grade(SeatGrade.VIP).price(150000).build();
        ReflectionTestUtils.setField(seat, "id", id);
        return seat;
    }
}
