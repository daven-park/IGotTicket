package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.dto.BookingResponse;
import com.ticketing.backend.domain.booking.entity.Booking;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.service.QueueAvailabilityService;
import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.domain.real.service.RealRoomStateService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.BookingConflictException;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.observability.TicketingMetrics;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.List;
import java.util.function.Supplier;

@Service
@RequiredArgsConstructor
public class BookingService {

    private final BookingRepository bookingRepository;
    private final UserRepository userRepository;
    private final BookingPersistenceService bookingPersistenceService;
    private final SeatReservationService seatReservationService;
    private final ConcertRepository concertRepository;
    private final TicketingMetrics metrics;

    private final QueueAvailabilityService queueAvailabilityService;
    private final RealRoomStateService realRooms;

    public BookingResponse createBooking(Authentication authentication, BookingCreateRequest request) {
        return createUserBooking(authentication, request, null, false);
    }

    public BookingResponse createBooking(Authentication authentication, BookingCreateRequest request,
                                         QueueAdmission admission) {
        return createUserBooking(authentication, request, admission, true);
    }

    private BookingResponse createUserBooking(Authentication authentication, BookingCreateRequest request,
                                              QueueAdmission admission, boolean checkNormalQueue) {
        Long userId = authenticatedUser(authentication).getId();
        Concert concert = concertRepository.findById(request.concertId()).orElse(null);
        if (concert != null && concert.getKind() == ConcertKind.REAL) {
            return createRealBooking(userId, request, admission, concert);
        }
        if (checkNormalQueue && admission == null) {
            if (concert == null) {
                throw new EntityNotFoundException("콘서트를 찾을 수 없습니다.");
            }
            if (queueAvailabilityService.isQueueRequired(concert)) {
                throw queueTokenRequired();
            }
        }
        return reserveAndBook(userId, request.seatId(), () -> bookingPersistenceService.createBooking(userId, request));
    }

    public BookingResponse createBotBooking(Long userId, BookingCreateRequest request) {
        if (findUser(userId).getRole() != UserRole.BOT) {
            throw new ForbiddenException("봇 계정만 내부 예매를 할 수 있습니다.");
        }
        return reserveAndBook(userId, request.seatId(), () -> bookingPersistenceService.createBooking(userId, request));
    }

    private BookingResponse createRealBooking(Long userId, BookingCreateRequest request,
                                              QueueAdmission admission, Concert concert) {
        Long concertId = concert.getId();
        realRooms.requireActiveRoom(concertId, userId);
        if (admission == null || !userId.equals(admission.userId()) || !concertId.equals(admission.concertId())) {
            throw queueTokenRequired();
        }

        if (concert.getAvailableSeats() == 0) {
            realRooms.closeIfSoldOut(concertId, userId);
            throw new BookingConflictException("모든 좌석이 매진되었습니다.");
        }

        try {
            return reserveAndBook(userId, request.seatId(),
                    () -> bookingPersistenceService.createRealBooking(userId, request));
        } catch (BookingConflictException e) {
            // A concurrent booking may have sold the last seat after the initial inventory read.
            realRooms.closeIfSoldOut(concertId, userId);
            throw e;
        }
    }

    private BookingResponse reserveAndBook(Long userId, Long seatId, Supplier<BookingResponse> persistBooking) {
        metrics.bookingAttempt();
        SeatReservationService.Reservation reservation = seatReservationService.tryReserve(seatId, userId);
        if (reservation == null) {
            metrics.bookingConflict("reservation_unavailable");
            throw new BookingConflictException("이미 예약 진행 중이거나 판매된 좌석입니다.");
        }

        try {
            BookingResponse response = persistBooking.get();
            // The separate transactional bean has returned only after DB commit succeeds.
            seatReservationService.confirm(reservation);
            metrics.bookingSuccess();
            return response;
        } catch (BookingConflictException e) {
            metrics.bookingConflict("database_conflict");
            // DB is still the source of truth. Cache the known-unavailable seat to avoid repeated lock attempts.
            seatReservationService.confirm(reservation);
            throw e;
        } catch (RuntimeException e) {
            metrics.bookingError(e.getClass().getSimpleName());
            seatReservationService.releasePending(reservation);
            throw e;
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

        if (booking.getConcert().getKind() == ConcertKind.REAL) {
            throw new RealModeException(HttpStatus.CONFLICT, "REAL_BOOKING_FINAL", "실전 예매는 취소할 수 없습니다.");
        }

        booking.cancel();
        booking.getSeat().release();
        int updatedConcerts = concertRepository.increaseAvailableSeats(booking.getConcert().getId());
        if (updatedConcerts != 1) {
            throw new IllegalStateException("잔여 좌석 집계를 복구할 수 없습니다. concertId="
                    + booking.getConcert().getId());
        }
        releaseConfirmedAfterCommit(booking.getSeat().getId());
        metrics.bookingCancel();
    }

    private ForbiddenException queueTokenRequired() {
        return new ForbiddenException("대기열 입장 토큰이 필요합니다.");
    }

    private AuthenticatedUser authenticatedUser(Authentication authentication) {
        if (authentication == null) {
            throw new UnauthorizedException("인증 정보가 없습니다.");
        }

        Object principal = authentication.getPrincipal();
        if (!(principal instanceof AuthenticatedUser authenticatedUser)) {
            throw new UnauthorizedException("유효하지 않은 인증 정보입니다.");
        }

        return authenticatedUser;
    }

    private User findAuthenticatedUser(Authentication authentication) {
        return findUser(authenticatedUser(authentication).getId());
    }

    private User findUser(Long userId) {
        return userRepository.findById(userId)
                .orElseThrow(() -> new EntityNotFoundException("사용자를 찾을 수 없습니다. id=" + userId));
    }

    private void releaseConfirmedAfterCommit(Long seatId) {
        if (!TransactionSynchronizationManager.isSynchronizationActive()) {
            seatReservationService.releaseConfirmed(seatId);
            return;
        }

        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                seatReservationService.releaseConfirmed(seatId);
            }
        });
    }

}
