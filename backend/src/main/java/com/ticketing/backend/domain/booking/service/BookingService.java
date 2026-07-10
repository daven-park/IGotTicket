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
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class BookingService {

    private final BookingRepository bookingRepository;
    private final UserRepository userRepository;
    private final SeatService seatService;

    @Transactional
    public BookingResponse createBooking(Authentication authentication, BookingCreateRequest request) {
        User user = findAuthenticatedUser(authentication);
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

    public List<BookingResponse> getMyBookings(Authentication authentication) {
        User user = findAuthenticatedUser(authentication);
        return bookingRepository.findByUserIdOrderByBookedAtDesc(user.getId())
                .stream()
                .map(BookingResponse::from)
                .toList();
    }

    @Transactional
    public void cancelBooking(Authentication authentication, Long bookingId) {
        User user = findAuthenticatedUser(authentication);
        Booking booking = bookingRepository.findWithDetailsById(bookingId)
                .orElseThrow(() -> new EntityNotFoundException("예매 내역을 찾을 수 없습니다. id=" + bookingId));

        if (!booking.getUser().getId().equals(user.getId())) {
            throw new UnauthorizedException("본인의 예매만 취소할 수 있습니다.");
        }

        booking.cancel();
        booking.getSeat().release();
        booking.getConcert().increaseAvailableSeats();
    }

    private User findAuthenticatedUser(Authentication authentication) {
        if (authentication == null) {
            throw new UnauthorizedException("인증 정보가 없습니다.");
        }

        Object principal = authentication.getPrincipal();
        if (!(principal instanceof AuthenticatedUser authenticatedUser)) {
            throw new UnauthorizedException("유효하지 않은 인증 정보입니다.");
        }

        return userRepository.findById(authenticatedUser.getId())
                .orElseThrow(() -> new EntityNotFoundException("사용자를 찾을 수 없습니다. id=" + authenticatedUser.getId()));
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
