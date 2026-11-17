package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.dto.BookingResponse;
import com.ticketing.backend.domain.booking.entity.BookingStatus;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.concert.service.ConcertService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ConcertInventoryConcurrencyIntegrationTest extends IntegrationTestSupport {

    @Autowired
    private BookingPersistenceService bookingPersistenceService;

    @Autowired
    private BookingService bookingService;

    @Autowired
    private BookingRepository bookingRepository;

    @Autowired
    private ConcertService concertService;

    @Autowired
    private ConcertRepository concertRepository;

    @Autowired
    private SeatRepository seatRepository;

    @Autowired
    private UserRepository userRepository;

    @Test
    void concurrentBookingsOfDifferentSeatsDecreaseConcertInventoryWithoutLostUpdates() throws Exception {
        User user = userRepository.save(User.builder()
                .email("inventory-load@test.com")
                .password("encoded-password")
                .name("Inventory Load")
                .role(UserRole.USER)
                .build());
        ConcertResponse created = concertService.createConcert(new ConcertCreateRequest(
                "Inventory Concurrency",
                "Load Test",
                "KSPO",
                LocalDateTime.now().plusDays(1),
                100000,
                null,
                ConcertStatus.AVAILABLE,
                List.of(new SeatPlanRequest("A", SeatGrade.VIP, 100000, 6, 6))
        ));
        List<Seat> seats = seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id());

        ExecutorService executor = Executors.newFixedThreadPool(seats.size());
        CountDownLatch start = new CountDownLatch(1);
        List<BookingResponse> responses = new ArrayList<>();
        try {
            List<Future<BookingResponse>> bookings = seats.stream()
                    .map(seat -> executor.submit(() -> {
                        start.await();
                        return bookingPersistenceService.createBooking(
                                user.getId(),
                                new BookingCreateRequest(created.id(), seat.getId())
                        );
                    }))
                    .toList();

            start.countDown();
            for (Future<BookingResponse> booking : bookings) {
                responses.add(booking.get(30, TimeUnit.SECONDS));
            }
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(10, TimeUnit.SECONDS));
        }

        Concert concert = concertRepository.findById(created.id()).orElseThrow();
        List<Seat> soldSeats = seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id());

        assertEquals(6, concert.getTotalSeats());
        assertEquals(0, concert.getAvailableSeats());
        assertEquals(ConcertStatus.SOLD_OUT, concert.getStatus());
        assertEquals(6, soldSeats.stream().filter(seat -> seat.getStatus() == SeatStatus.SOLD).count());
        assertEquals(List.of(0, 1, 2, 3, 4, 5), responses.stream()
                .map(response -> response.concert().availableSeats())
                .sorted()
                .toList());
    }

    @Test
    void concurrentCancellationsRestoreConcertInventoryWithoutLostUpdates() throws Exception {
        User user = userRepository.save(User.builder()
                .email("inventory-cancel@test.com")
                .password("encoded-password")
                .name("Inventory Cancel")
                .role(UserRole.USER)
                .build());
        ConcertResponse created = concertService.createConcert(new ConcertCreateRequest(
                "Inventory Cancellation",
                "Load Test",
                "KSPO",
                LocalDateTime.now().plusDays(1),
                100000,
                null,
                ConcertStatus.AVAILABLE,
                List.of(new SeatPlanRequest("A", SeatGrade.VIP, 100000, 6, 6))
        ));
        List<Seat> seats = seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id());
        List<BookingResponse> bookings = seats.stream()
                .map(seat -> bookingPersistenceService.createBooking(
                        user.getId(),
                        new BookingCreateRequest(created.id(), seat.getId())
                ))
                .toList();
        AuthenticatedUser principal = AuthenticatedUser.from(user);
        Authentication authentication = new UsernamePasswordAuthenticationToken(
                principal,
                null,
                principal.getAuthorities()
        );

        ExecutorService executor = Executors.newFixedThreadPool(bookings.size());
        CountDownLatch start = new CountDownLatch(1);
        try {
            List<Future<Void>> cancellations = bookings.stream()
                    .map(booking -> executor.submit((Callable<Void>) () -> {
                        start.await();
                        bookingService.cancelBooking(authentication, booking.id());
                        return null;
                    }))
                    .toList();

            start.countDown();
            for (Future<Void> cancellation : cancellations) {
                cancellation.get(30, TimeUnit.SECONDS);
            }
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(10, TimeUnit.SECONDS));
        }

        Concert concert = concertRepository.findById(created.id()).orElseThrow();
        List<Seat> availableSeats = seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id());

        assertEquals(6, concert.getTotalSeats());
        assertEquals(6, concert.getAvailableSeats());
        assertEquals(ConcertStatus.AVAILABLE, concert.getStatus());
        assertEquals(6, availableSeats.stream()
                .filter(seat -> seat.getStatus() == SeatStatus.AVAILABLE)
                .count());
        assertEquals(6, bookingRepository.findByUserIdOrderByBookedAtDesc(user.getId()).stream()
                .filter(booking -> booking.getStatus() == BookingStatus.CANCELLED)
                .count());
    }

    @Test
    void concurrentBookingsOfSameSeatCommitExactlyOneBooking() throws Exception {
        User user = concurrentUser();
        ConcertResponse created = oneSeatConcert();
        Seat seat = seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id()).get(0);
        List<Boolean> outcomes = race(6, () -> {
            try {
                bookingPersistenceService.createBooking(user.getId(), new BookingCreateRequest(created.id(), seat.getId()));
                return true;
            } catch (com.ticketing.backend.global.exception.BookingConflictException expected) {
                return false;
            }
        });
        assertEquals(1, outcomes.stream().filter(Boolean::booleanValue).count());
        assertEquals(1, bookingRepository.count());
        assertEquals(SeatStatus.SOLD, seatRepository.findById(seat.getId()).orElseThrow().getStatus());
        Concert concert = concertRepository.findById(created.id()).orElseThrow();
        assertEquals(0, concert.getAvailableSeats());
        assertEquals(ConcertStatus.SOLD_OUT, concert.getStatus());
    }

    @Test
    void concurrentCancellationOfSameBookingRestoresInventoryExactlyOnce() throws Exception {
        User user = concurrentUser();
        ConcertResponse created = oneSeatConcert();
        Seat seat = seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id()).get(0);
        BookingResponse booking = bookingPersistenceService.createBooking(user.getId(),
                new BookingCreateRequest(created.id(), seat.getId()));
        AuthenticatedUser principal = AuthenticatedUser.from(user);
        Authentication authentication = new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities());
        List<Boolean> outcomes = race(6, () -> {
            try {
                bookingService.cancelBooking(authentication, booking.id());
                return true;
            } catch (com.ticketing.backend.global.exception.BookingConflictException expected) {
                return false;
            }
        });
        assertEquals(1, outcomes.stream().filter(Boolean::booleanValue).count());
        assertEquals(BookingStatus.CANCELLED, bookingRepository.findById(booking.id()).orElseThrow().getStatus());
        assertEquals(SeatStatus.AVAILABLE, seatRepository.findById(seat.getId()).orElseThrow().getStatus());
        Concert concert = concertRepository.findById(created.id()).orElseThrow();
        assertEquals(1, concert.getAvailableSeats());
        assertEquals(ConcertStatus.AVAILABLE, concert.getStatus());
    }

    private List<Boolean> race(int workers, Callable<Boolean> operation) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        try {
            List<Future<Boolean>> futures = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("concurrency start deadline exceeded");
                    }
                    return operation.call();
                }));
            }
            assertTrue(ready.await(10, TimeUnit.SECONDS));
            start.countDown();
            List<Boolean> results = new ArrayList<>();
            for (Future<Boolean> future : futures) {
                results.add(future.get(30, TimeUnit.SECONDS));
            }
            return results;
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(10, TimeUnit.SECONDS));
        }
    }

    private User concurrentUser() {
        return userRepository.save(User.builder().email(java.util.UUID.randomUUID() + "@example.test")
                .password(java.util.UUID.randomUUID().toString()).name("Concurrency").build());
    }

    private ConcertResponse oneSeatConcert() {
        return concertService.createConcert(new ConcertCreateRequest("Single seat", "Artist", "Venue",
                LocalDateTime.now().plusDays(1), 10000, null, ConcertStatus.AVAILABLE,
                List.of(new SeatPlanRequest("A", SeatGrade.VIP, 10000, 1, 1))));
    }
}
