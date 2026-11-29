package com.ticketing.backend.domain.booking;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.dto.BookingResponse;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.booking.service.BookingPersistenceService;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.concert.service.ConcertService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.DisplayName;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class BookingApiIntegrationTest extends IntegrationTestSupport {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired JwtUtil jwt;
    @Autowired BookingPersistenceService bookings;
    @Autowired BookingRepository bookingRepository;
    @Autowired ConcertService concerts;
    @Autowired ConcertRepository concertRepository;
    @Autowired SeatRepository seats;
    @Autowired UserRepository users;
    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redis;

    @Test
    void obs22CountsBothDirectionsEvenWhenAggregateSeatTotalsMatch() {
        User owner = user();
        ConcertResponse concert = concert();
        List<Seat> concertSeats = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concert.id());
        Long first = concertSeats.get(0).getId();
        Long second = concertSeats.get(1).getId();
        bookings.createBooking(owner.getId(), new BookingCreateRequest(concert.id(), first));
        assertThat(bookingRepository.countInconsistentSeats()).isZero();

        jdbc.update("UPDATE seats SET status='AVAILABLE' WHERE id=?", first);
        jdbc.update("UPDATE seats SET status='SOLD' WHERE id=?", second);
        assertThat(bookingRepository.countInconsistentSeats()).isEqualTo(2);

        jdbc.update("UPDATE bookings SET status='CANCELLED' WHERE seat_id=?", first);
        jdbc.update("UPDATE seats SET status='AVAILABLE' WHERE id=?", second);
        assertThat(bookingRepository.countInconsistentSeats()).isZero();
    }

    @Test
    @DisplayName("DEMO-08 cancelled seat can be booked again while retaining both users' history")
    void cancelledSeatCanBeRebookedWithoutDeletingHistory() throws Exception {
        User first = user();
        User next = user();
        ConcertResponse concert = concert();
        Seat seat = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concert.id()).get(0);
        BookingCreateRequest request = new BookingCreateRequest(concert.id(), seat.getId());
        String original = mvc.perform(post("/api/bookings").header(HttpHeaders.AUTHORIZATION, bearer(first))
                        .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(request)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        long originalId = mapper.readTree(original).path("data").path("id").asLong();
        mvc.perform(delete("/api/bookings/{id}", originalId).header(HttpHeaders.AUTHORIZATION, bearer(first)))
                .andExpect(status().isNoContent());
        mvc.perform(post("/api/bookings").header(HttpHeaders.AUTHORIZATION, bearer(next))
                        .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(request)))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.userId").value(next.getId()))
                .andExpect(jsonPath("$.data.status").value("CONFIRMED"));
        assertThat(bookingRepository.count()).isEqualTo(2);
        assertThat(bookingRepository.findById(originalId).orElseThrow().getStatus().name()).isEqualTo("CANCELLED");
        assertThat(bookingRepository.findById(originalId).orElseThrow().getCancelledAt()).isNotNull();
        assertThat(seats.findById(seat.getId()).orElseThrow().getStatus()).isEqualTo(SeatStatus.SOLD);
        assertThat(concertRepository.findById(concert.id()).orElseThrow().getAvailableSeats()).isEqualTo(2);
        mvc.perform(get("/api/bookings/me").header(HttpHeaders.AUTHORIZATION, bearer(first)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].status").value("CANCELLED"));
        mvc.perform(get("/api/bookings/me").header(HttpHeaders.AUTHORIZATION, bearer(next)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].status").value("CONFIRMED"));
    }

    @Test
    @DisplayName("DEMO-08 database enforces one confirmed booking per seat independently of service checks")
    void databaseRejectsTwoConfirmedBookingsForTheSameSeat() {
        User owner = user();
        ConcertResponse concert = concert();
        Seat seat = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concert.id()).get(0);
        BookingResponse booking = bookings.createBooking(owner.getId(), new BookingCreateRequest(concert.id(), seat.getId()));
        assertThatThrownBy(() -> jdbc.update("""
                INSERT INTO bookings(user_id,concert_id,seat_id,status,total_price,booked_at)
                SELECT user_id,concert_id,seat_id,'CONFIRMED',total_price,CURRENT_TIMESTAMP FROM bookings WHERE id = ?
                """, booking.id())).isInstanceOf(org.springframework.dao.DataIntegrityViolationException.class);
        assertThat(bookingRepository.count()).isEqualTo(1);
        assertThat(concertRepository.findById(concert.id()).orElseThrow().getAvailableSeats()).isEqualTo(2);
    }

    @Test
    void myBookingsAreIsolatedOrderedAndMappedIncludingCancelledBookings() throws Exception {
        User owner = user();
        User other = user();
        ConcertResponse concert = concert();
        List<Seat> concertSeats = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concert.id());
        BookingResponse older = bookings.createBooking(owner.getId(), new BookingCreateRequest(concert.id(), concertSeats.get(0).getId()));
        BookingResponse newer = bookings.createBooking(owner.getId(), new BookingCreateRequest(concert.id(), concertSeats.get(1).getId()));
        bookings.createBooking(other.getId(), new BookingCreateRequest(concert.id(), concertSeats.get(2).getId()));
        jdbc.update("UPDATE bookings SET booked_at = ? WHERE id = ?", LocalDateTime.now().minusDays(2), older.id());
        jdbc.update("UPDATE bookings SET booked_at = ? WHERE id = ?", LocalDateTime.now().minusDays(1), newer.id());
        mvc.perform(delete("/api/bookings/{id}", older.id()).header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isNoContent());
        mvc.perform(get("/api/bookings/me").header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(2))
                .andExpect(jsonPath("$.data[0].id").value(newer.id()))
                .andExpect(jsonPath("$.data[0].userId").value(owner.getId()))
                .andExpect(jsonPath("$.data[0].totalPrice").value(10000))
                .andExpect(jsonPath("$.data[0].concert.id").value(concert.id()))
                .andExpect(jsonPath("$.data[0].seat.id").value(concertSeats.get(1).getId()))
                .andExpect(jsonPath("$.data[0].bookedAt").isNotEmpty())
                .andExpect(jsonPath("$.data[1].status").value("CANCELLED"));
    }

    @Test
    void newUserHasEmptyBookingList() throws Exception {
        mvc.perform(get("/api/bookings/me").header(HttpHeaders.AUTHORIZATION, bearer(user())))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data").isEmpty());
    }

    @Test
    void cancellationRestoresDatabaseAndReleasesConfirmedRedisKeyOnlyOnce() throws Exception {
        User owner = user();
        ConcertResponse concert = concert();
        Seat seat = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concert.id()).get(0);
        String response = mvc.perform(post("/api/bookings").header(HttpHeaders.AUTHORIZATION, bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(new BookingCreateRequest(concert.id(), seat.getId()))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.status").value("CONFIRMED"))
                .andExpect(jsonPath("$.data.seat.status").value("SOLD"))
                .andReturn().getResponse().getContentAsString();
        long id = mapper.readTree(response).path("data").path("id").asLong();
        assertThat(redis.opsForValue().get("booking:seat-reservation:" + seat.getId()))
                .isEqualTo("CONFIRMED:" + owner.getId());
        mvc.perform(delete("/api/bookings/{id}", id).header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isNoContent()).andExpect(content().string(""));
        mvc.perform(delete("/api/bookings/{id}", id).header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isConflict());
        assertThat(seats.findById(seat.getId()).orElseThrow().getStatus()).isEqualTo(SeatStatus.AVAILABLE);
        assertThat(concertRepository.findById(concert.id()).orElseThrow().getAvailableSeats()).isEqualTo(3);
        assertThat(bookingRepository.findById(id).orElseThrow().getCancelledAt()).isNotNull();
        assertThat(redis.hasKey("booking:seat-reservation:" + seat.getId())).isFalse();
    }

    @Test
    void cancellationOfAnotherUsersBookingOrUnknownIdDoesNotMutateInventory() throws Exception {
        User owner = user();
        User other = user();
        ConcertResponse concert = concert();
        Seat seat = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concert.id()).get(0);
        BookingResponse booking = bookings.createBooking(owner.getId(), new BookingCreateRequest(concert.id(), seat.getId()));
        // Current API contract uses UnauthorizedException for an ownership mismatch.
        mvc.perform(delete("/api/bookings/{id}", booking.id()).header(HttpHeaders.AUTHORIZATION, bearer(other)))
                .andExpect(status().isUnauthorized());
        mvc.perform(delete("/api/bookings/{id}", Long.MAX_VALUE).header(HttpHeaders.AUTHORIZATION, bearer(owner)))
                .andExpect(status().isNotFound());
        assertThat(bookingRepository.findById(booking.id()).orElseThrow().getStatus().name()).isEqualTo("CONFIRMED");
        assertThat(seats.findById(seat.getId()).orElseThrow().getStatus()).isEqualTo(SeatStatus.SOLD);
        assertThat(concertRepository.findById(concert.id()).orElseThrow().getAvailableSeats()).isEqualTo(2);
    }

    @Test
    void allBookingEndpointsRequireAuthentication() throws Exception {
        mvc.perform(get("/api/bookings/me")).andExpect(status().isUnauthorized());
        mvc.perform(delete("/api/bookings/{id}", 1L)).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/bookings").contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsString(new BookingCreateRequest(1L, 1L))))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void missingBookingRequestIdsAreRejectedBeforeReservation() throws Exception {
        User owner = user();
        for (BookingCreateRequest request : List.of(new BookingCreateRequest(null, 1L), new BookingCreateRequest(1L, null))) {
            mvc.perform(post("/api/bookings").header(HttpHeaders.AUTHORIZATION, bearer(owner))
                            .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(request)))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        }
        assertThat(bookingRepository.count()).isZero();
        assertThat(redis.keys("booking:seat-reservation:*")).isEmpty();
    }

    @Test
    void seatFromDifferentConcertIsRejectedAndPendingReservationIsCompensated() throws Exception {
        User owner = user();
        ConcertResponse first = concert();
        ConcertResponse second = concert();
        Seat seat = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(first.id()).get(0);
        mvc.perform(post("/api/bookings").header(HttpHeaders.AUTHORIZATION, bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(new BookingCreateRequest(second.id(), seat.getId()))))
                .andExpect(status().isBadRequest());
        assertThat(bookingRepository.count()).isZero();
        assertThat(seats.findById(seat.getId()).orElseThrow().getStatus()).isEqualTo(SeatStatus.AVAILABLE);
        assertThat(redis.hasKey("booking:seat-reservation:" + seat.getId())).isFalse();
    }

    private ConcertResponse concert() {
        return concerts.createConcert(new ConcertCreateRequest("Booking", "Artist", "Venue",
                LocalDateTime.now().plusDays(1), 10000, null, null,
                List.of(new SeatPlanRequest("A", SeatGrade.VIP, 10000, 3, 3))));
    }

    private User user() {
        return users.save(User.builder().email(UUID.randomUUID() + "@example.test")
                .password(UUID.randomUUID().toString()).name("User").build());
    }

    private String bearer(User user) {
        return "Bearer " + jwt.createAccessToken(user.getId(), user.getEmail(), user.getRole().name());
    }
}
