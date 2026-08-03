package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.dto.BookingResponse;
import com.ticketing.backend.domain.booking.entity.Booking;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.service.SeatService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.BookingConflictException;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class BookingPersistenceService {

    private final BookingRepository bookingRepository;
    private final UserRepository userRepository;
    private final SeatService seatService;

    /**
     * Invoked only after Redis has granted the caller the seat reservation.
     * Keeping this transaction in a separate bean prevents rejected callers from acquiring a DB connection.
     */
    @Transactional
    public BookingResponse createBooking(Long userId, BookingCreateRequest request) {
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new EntityNotFoundException("사용자를 찾을 수 없습니다. id=" + userId));
        Seat seat = seatService.lockAvailableSeat(request.concertId(), request.seatId());
        Concert concert = seat.getConcert();

        validateBookable(concert, seat);
        seat.confirm();
        concert.decreaseAvailableSeats();

        Booking booking = Booking.builder()
                .user(user)
                .concert(concert)
                .seat(seat)
                .totalPrice(seat.getPrice())
                .build();

        try {
            return BookingResponse.from(bookingRepository.save(booking));
        } catch (DataIntegrityViolationException e) {
            throw new BookingConflictException("이미 예약된 좌석입니다.");
        }
    }

    private void validateBookable(Concert concert, Seat seat) {
        if (concert.getStatus() != ConcertStatus.AVAILABLE) {
            throw new BookingConflictException("예매 가능한 콘서트가 아닙니다. 현재 상태: " + concert.getStatus());
        }

        if (seat.getStatus() != SeatStatus.AVAILABLE) {
            throw new BookingConflictException("이미 예약된 좌석입니다. 현재 상태: " + seat.getStatus());
        }
    }
}
