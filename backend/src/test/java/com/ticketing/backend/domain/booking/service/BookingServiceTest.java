package com.ticketing.backend.domain.booking.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.dto.BookingResponse;
import com.ticketing.backend.domain.booking.entity.Booking;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.domain.real.service.RealRoomStateService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.BookingConflictException;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.ReservationUnavailableException;
import com.ticketing.backend.global.observability.TicketingMetrics;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(MockitoExtension.class)
class BookingServiceTest {

    @Mock private BookingRepository bookingRepository;
    @Mock private UserRepository userRepository;
    @Mock private BookingPersistenceService bookingPersistenceService;
    @Mock private SeatReservationService seatReservationService;
    @Mock private ConcertRepository concertRepository;
    @Mock private TicketingMetrics metrics;
    @Mock private RealRoomStateService realRooms;
    @InjectMocks private BookingService bookingService;

    @Test
    void createBookingEntersDatabaseTransactionOnlyAfterRedisReservation() {
        // Redis 선점에 성공한 요청만 별도 DB transaction 경로로 전달되는지 검증한다.
        User user = createUser(1L);
        Authentication authentication = authentication(user);
        BookingCreateRequest request = new BookingCreateRequest(1L, 1L);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);
        BookingResponse response = new BookingResponse(1L, null, null, 1L, "CONFIRMED", null, 150000);

        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(bookingPersistenceService.createBooking(1L, request)).thenReturn(response);

        assertEquals(response, bookingService.createBooking(authentication, request));

        verify(bookingPersistenceService).createBooking(1L, request);
        verify(seatReservationService).confirm(reservation);
        verifyNoInteractions(userRepository, bookingRepository);
    }

    @Test
    void createBookingRejectsRedisReservationBeforeAnyDatabaseInteraction() {
        // 이미 선점/판매된 좌석은 409으로 끝나며 DB repository나 transaction을 건드리지 않아야 한다.
        Authentication authentication = authentication(createUser(1L));
        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(null);

        assertThrows(BookingConflictException.class,
                () -> bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L)));

        verifyNoInteractions(bookingPersistenceService, userRepository, bookingRepository);
    }

    @Test
    void createBookingConfirmsRedisWhenDatabaseReportsSeatConflict() {
        // Redis key가 유실됐더라도 DB가 SOLD를 source of truth로 판정하면 confirmed key를 다시 만든다.
        Authentication authentication = authentication(createUser(1L));
        BookingCreateRequest request = new BookingCreateRequest(1L, 1L);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);
        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(bookingPersistenceService.createBooking(eq(1L), any()))
                .thenThrow(new BookingConflictException("already sold"));

        assertThrows(BookingConflictException.class, () -> bookingService.createBooking(authentication, request));

        verify(seatReservationService).confirm(reservation);
    }

    @Test
    void createBookingReleasesPendingReservationWhenDatabasePreparationFails() {
        // DB 조회·검증 중 예외가 나면 90초 TTL만 기다리지 않고 pending 선점을 즉시 보상 해제한다.
        Authentication authentication = authentication(createUser(1L));
        BookingCreateRequest request = new BookingCreateRequest(1L, 1L);
        SeatReservationService.Reservation reservation = reservation(1L, 1L);
        when(seatReservationService.tryReserve(1L, 1L)).thenReturn(reservation);
        when(bookingPersistenceService.createBooking(eq(1L), any()))
                .thenThrow(new jakarta.persistence.EntityNotFoundException("missing user"));

        assertThrows(jakarta.persistence.EntityNotFoundException.class,
                () -> bookingService.createBooking(authentication, request));

        verify(seatReservationService).releasePending(reservation);
    }

    @Test
    void createBookingDoesNotEnterDatabaseWhenRedisIsUnavailable() {
        // Redis 장애는 DB fallback이 아닌 fail-closed 503 경로여야 하므로 DB 진입이 없어야 한다.
        Authentication authentication = authentication(createUser(1L));
        ReservationUnavailableException unavailable = new ReservationUnavailableException("redis down", new RuntimeException());
        when(seatReservationService.tryReserve(1L, 1L)).thenThrow(unavailable);

        assertThrows(ReservationUnavailableException.class,
                () -> bookingService.createBooking(authentication, new BookingCreateRequest(1L, 1L)));

        verifyNoInteractions(bookingPersistenceService, userRepository, bookingRepository);
    }

    @Test
    void cancelBookingReleasesConfirmedRedisReservationAfterCancellation() {
        // 예매 취소가 확정되면 좌석/재고를 되돌리고, 같은 좌석의 CONFIRMED Redis key도 해제해야 한다.
        User user = createUser(1L);
        Authentication authentication = authentication(user);
        Booking booking = org.mockito.Mockito.mock(Booking.class);
        Seat seat = org.mockito.Mockito.mock(Seat.class);
        Concert concert = org.mockito.Mockito.mock(Concert.class);
        when(booking.getUser()).thenReturn(user);
        when(booking.getSeat()).thenReturn(seat);
        when(booking.getConcert()).thenReturn(concert);
        when(seat.getId()).thenReturn(7L);
        when(concert.getId()).thenReturn(9L);
        when(concertRepository.increaseAvailableSeats(9L)).thenReturn(1);
        when(userRepository.findById(1L)).thenReturn(java.util.Optional.of(user));
        when(bookingRepository.findWithDetailsById(3L)).thenReturn(java.util.Optional.of(booking));

        bookingService.cancelBooking(authentication, 3L);

        verify(booking).cancel();
        verify(seat).release();
        verify(concertRepository).increaseAvailableSeats(9L);
        verify(seatReservationService).releaseConfirmed(7L);
    }

    @Test
    void createBookingRejectsMissingAndUnsupportedAuthenticationBeforeRedis() {
        BookingCreateRequest request = new BookingCreateRequest(1L, 1L);
        assertThrows(com.ticketing.backend.global.exception.UnauthorizedException.class,
                () -> bookingService.createBooking(null, request));
        Authentication unsupported = new UsernamePasswordAuthenticationToken("not-a-domain-user", null);
        assertThrows(com.ticketing.backend.global.exception.UnauthorizedException.class,
                () -> bookingService.createBooking(unsupported, request));
        verifyNoInteractions(seatReservationService, bookingPersistenceService);
    }

    @Test
    void bookingQueriesRejectDeletedUser() {
        when(userRepository.findById(1L)).thenReturn(java.util.Optional.empty());
        assertThrows(jakarta.persistence.EntityNotFoundException.class,
                () -> bookingService.getMyBookings(authentication(createUser(1L))));
        verifyNoInteractions(bookingRepository);
    }

    @Test
    void cancellationRejectsMissingBooking() {
        User user = createUser(1L);
        when(userRepository.findById(1L)).thenReturn(java.util.Optional.of(user));
        when(bookingRepository.findWithDetailsById(3L)).thenReturn(java.util.Optional.empty());
        assertThrows(jakarta.persistence.EntityNotFoundException.class,
                () -> bookingService.cancelBooking(authentication(user), 3L));
        verifyNoInteractions(concertRepository, seatReservationService);
    }

    @Test
    void failedInventoryRestorationDoesNotReleaseRedisReservation() {
        User user = createUser(1L);
        Booking booking = org.mockito.Mockito.mock(Booking.class);
        Seat seat = org.mockito.Mockito.mock(Seat.class);
        Concert concert = org.mockito.Mockito.mock(Concert.class);
        when(userRepository.findById(1L)).thenReturn(java.util.Optional.of(user));
        when(bookingRepository.findWithDetailsById(3L)).thenReturn(java.util.Optional.of(booking));
        when(booking.getUser()).thenReturn(user);
        when(booking.getSeat()).thenReturn(seat);
        when(booking.getConcert()).thenReturn(concert);
        when(concert.getId()).thenReturn(9L);
        when(concertRepository.increaseAvailableSeats(9L)).thenReturn(0);
        assertThrows(IllegalStateException.class, () -> bookingService.cancelBooking(authentication(user), 3L));
        verifyNoInteractions(seatReservationService);
    }

    @Test
    void cancellationDefersRedisReleaseUntilSuccessfulCommit() {
        User user = createUser(1L);
        Booking booking = org.mockito.Mockito.mock(Booking.class);
        Seat seat = org.mockito.Mockito.mock(Seat.class);
        Concert concert = org.mockito.Mockito.mock(Concert.class);
        when(userRepository.findById(1L)).thenReturn(java.util.Optional.of(user));
        when(bookingRepository.findWithDetailsById(3L)).thenReturn(java.util.Optional.of(booking));
        when(booking.getUser()).thenReturn(user);
        when(booking.getSeat()).thenReturn(seat);
        when(booking.getConcert()).thenReturn(concert);
        when(seat.getId()).thenReturn(7L);
        when(concert.getId()).thenReturn(9L);
        when(concertRepository.increaseAvailableSeats(9L)).thenReturn(1);
        org.springframework.transaction.support.TransactionSynchronizationManager.initSynchronization();
        try {
            bookingService.cancelBooking(authentication(user), 3L);
            verifyNoInteractions(seatReservationService);
            var callbacks = org.springframework.transaction.support.TransactionSynchronizationManager.getSynchronizations();
            assertEquals(1, callbacks.size());
            callbacks.get(0).afterCommit();
            verify(seatReservationService).releaseConfirmed(7L);
        } finally {
            org.springframework.transaction.support.TransactionSynchronizationManager.clearSynchronization();
        }
    }

    @Test
    void rolledBackCancellationNeverReleasesConfirmedReservation() {
        User user = createUser(1L);
        Booking booking = org.mockito.Mockito.mock(Booking.class);
        Seat seat = org.mockito.Mockito.mock(Seat.class);
        Concert concert = org.mockito.Mockito.mock(Concert.class);
        when(userRepository.findById(1L)).thenReturn(java.util.Optional.of(user));
        when(bookingRepository.findWithDetailsById(3L)).thenReturn(java.util.Optional.of(booking));
        when(booking.getUser()).thenReturn(user);
        when(booking.getSeat()).thenReturn(seat);
        when(booking.getConcert()).thenReturn(concert);
        when(seat.getId()).thenReturn(7L);
        when(concert.getId()).thenReturn(9L);
        when(concertRepository.increaseAvailableSeats(9L)).thenReturn(1);
        org.springframework.transaction.support.TransactionSynchronizationManager.initSynchronization();
        try {
            bookingService.cancelBooking(authentication(user), 3L);
            var callbacks = org.springframework.transaction.support.TransactionSynchronizationManager.getSynchronizations();
            callbacks.forEach(callback -> callback.afterCompletion(
                    org.springframework.transaction.support.TransactionSynchronization.STATUS_ROLLED_BACK));
            verifyNoInteractions(seatReservationService);
        } finally {
            org.springframework.transaction.support.TransactionSynchronizationManager.clearSynchronization();
        }
    }

    private SeatReservationService.Reservation reservation(Long seatId, Long userId) {
        return new SeatReservationService.Reservation(seatId, "PENDING:" + userId, "CONFIRMED:" + userId);
    }

    @Test
    @DisplayName("UIR-REAL-04 봇 내부 예매는 기존 좌석 선점과 확정을 한 번만 실행한다")
    void createBotBooking_reservesAndConfirmsExactlyOnce() {
        User bot = User.builder().role(UserRole.BOT).build();
        ReflectionTestUtils.setField(bot, "id", 9L);
        BookingCreateRequest request = new BookingCreateRequest(1L, 2L);
        SeatReservationService.Reservation reservation = reservation(2L, 9L);
        BookingResponse response = new BookingResponse(1L, null, null, 9L, "CONFIRMED", null, 150000);
        when(userRepository.findById(9L)).thenReturn(Optional.of(bot));
        when(seatReservationService.tryReserve(2L, 9L)).thenReturn(reservation);
        when(bookingPersistenceService.createBooking(9L, request)).thenReturn(response);

        assertEquals(response, bookingService.createBotBooking(9L, request));

        var order = inOrder(seatReservationService, bookingPersistenceService);
        order.verify(seatReservationService).tryReserve(2L, 9L);
        order.verify(bookingPersistenceService).createBooking(9L, request);
        order.verify(seatReservationService).confirm(reservation);
        order.verifyNoMoreInteractions();
    }

    @Test
    @DisplayName("Internal bot booking rejects a non-BOT account before reservation")
    void createBotBooking_nonBot_rejectsBeforeReservation() {
        when(userRepository.findById(1L)).thenReturn(Optional.of(createUser(1L)));

        assertThrows(ForbiddenException.class,
                () -> bookingService.createBotBooking(1L, new BookingCreateRequest(1L, 2L)));

        verifyNoInteractions(seatReservationService, bookingPersistenceService);
    }

    @Test
    @DisplayName("REAL booking rejects an admission for another user or concert")
    void createBooking_mismatchedRealAdmission_rejectsBeforeReservation() {
        var concert = mock(Concert.class);
        when(concert.getId()).thenReturn(1L);
        when(concert.getKind()).thenReturn(ConcertKind.REAL);
        when(concertRepository.findById(1L)).thenReturn(Optional.of(concert));
        var authentication = authentication(createUser(1L));
        var request = new BookingCreateRequest(1L, 2L);
        var wrongUser = new QueueAdmission(UUID.randomUUID(), 3L, 1L, "wrong-user");
        var wrongConcert = new QueueAdmission(UUID.randomUUID(), 1L, 3L, "wrong-concert");

        assertThrows(ForbiddenException.class, () -> bookingService.createBooking(authentication, request, wrongUser));
        assertThrows(ForbiddenException.class, () -> bookingService.createBooking(authentication, request, wrongConcert));

        verifyNoInteractions(seatReservationService, bookingPersistenceService);
    }

    private Authentication authentication(User user) {
        AuthenticatedUser principal = AuthenticatedUser.from(user);
        return new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities());
    }

    private User createUser(Long id) {
        User user = User.builder().email("user@test.com").password(java.util.UUID.randomUUID().toString())
                .name("테스트유저").role(UserRole.USER).build();
        ReflectionTestUtils.setField(user, "id", id);
        return user;
    }
}

class RealBookingServiceTest extends RealModeTestSupport {

    @Autowired
    private QueueAdmissionScheduler scheduler;

    @Test
    @DisplayName("UIR-REAL-11 결과는 소유자의 첫 성공 예매 좌석과 시각을 보존한다")
    void booking_success_recordsFirstBookingAndClosesRoom() throws Exception {
        long owner = createUser("first-booking@example.test");
        var room = createRoom(owner);
        long roomId = room.get("roomId").asLong();
        long concert = room.get("concertId").asLong();
        var now = Instant.now();
        setRoomTimes(roomId, now.minusSeconds(5), now.plusSeconds(1800));
        var seats = db.queryForList("SELECT id FROM seats WHERE concert_id = ? ORDER BY id LIMIT 2",
                Long.class, concert);
        var json = new ObjectMapper();
        String entered = mvc.perform(as(post("/api/queue/enter"), owner).contentType("application/json")
                        .content("""
                                {"concertId":%d,"clientId":"booking-tab"}
                                """.formatted(concert)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        scheduler.processQueues();
        String uuid = json.readTree(entered).at("/data/uuid").asText();
        String tokenBody = mvc.perform(as(get("/api/queue/token/{uuid}", uuid), owner)
                        .header("X-Queue-Client-Id", "booking-tab"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String token = json.readTree(tokenBody).at("/data/token").asText();

        mvc.perform(as(post("/api/bookings"), owner).contentType("application/json")
                        .header("X-Queue-Token", token)
                        .content("""
                                {"concertId":%d,"seatId":%d}
                                """.formatted(concert, seats.get(0))))
                .andExpect(status().isCreated());

        assertEquals("CLOSED", db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, roomId));
        var first = db.queryForMap("""
                SELECT click_ms, queue_position, queue_total, booked_seat_id, booked_at
                FROM real_room_entries WHERE room_id = ? AND user_id = ?
                """, roomId, owner);
        assertEquals(seats.get(0), first.get("booked_seat_id"));
        var bookedAt = db.queryForObject("SELECT booked_at FROM bookings WHERE user_id = ?",
                LocalDateTime.class, owner);
        var resultBookedAt = db.queryForObject("SELECT booked_at FROM real_room_entries WHERE room_id = ?",
                OffsetDateTime.class, roomId);
        assertThat(resultBookedAt.toInstant()).isEqualTo(bookedAt.atZone(ZoneId.systemDefault()).toInstant());
        mvc.perform(as(post("/api/bookings"), owner).contentType("application/json")
                        .content("""
                                {"concertId":%d,"seatId":%d}
                                """.formatted(concert, seats.get(1))))
                .andExpect(status().isGone());
        assertEquals(first, db.queryForMap("""
                SELECT click_ms, queue_position, queue_total, booked_seat_id, booked_at
                FROM real_room_entries WHERE room_id = ? AND user_id = ?
                """, roomId, owner));
    }
}
