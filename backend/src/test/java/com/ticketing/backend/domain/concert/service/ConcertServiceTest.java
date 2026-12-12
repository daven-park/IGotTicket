package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.global.exception.ConcertUpdateNotAllowedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ConcertServiceTest {

    @Nested
    @DisplayName("UIR-REAL-02")
    class RealVisibility extends RealModeTestSupport {

        @Autowired ConcertService service;

        @Test
        @DisplayName("UIR-REAL-02 목록과 검색의 페이지 및 총 건수에서 실전 공연을 제외한다")
        void listAndSearch_excludeRealConcertsBeforePagination() throws Exception {
            createRoom(createUser("owner@example.test"));
            long first = normalConcert("노을빛 Title", "Artist", 1);
            long second = normalConcert("Other Title", "노을빛 Artist", 2);

            for (String search : new String[]{null, " 노을빛 "}) {
                var page = service.getConcerts(search, 0, 1);
                assertThat(page.totalElements()).isEqualTo(2);
                assertThat(page.totalPages()).isEqualTo(2);
                assertThat(page.content()).extracting(ConcertResponse::id).containsExactly(first);
                assertThat(service.getConcerts(search, 1, 1).content())
                        .extracting(ConcertResponse::id).containsExactly(second);
            }
        }

        @Test
        @DisplayName("UIR-REAL-02 좌석 게임의 공연 포스터와 좌석 읽기에서 실전 공연을 제외한다")
        void practiceRead_usesOnlyNormalConcertsAndSeats() throws Exception {
            long owner = createUser("owner@example.test");
            long real = createRoom(owner).get("concertId").asLong();
            long normal = normalConcert("Poster Concert", "Artist", 1);
            db.update("""
                    INSERT INTO seats (concert_id, section, seat_row, seat_number, grade, price, status, created_at, updated_at)
                    VALUES (?, 'A', '1', 1, 'R', 1000, 'AVAILABLE', now(), now())
                    """, normal);

            var concerts = service.getConcerts(null, 0, 20).content();
            assertThat(concerts).singleElement().satisfies(concert -> {
                assertThat(concert.id()).isEqualTo(normal);
                assertThat(concert.imageUrl()).isEqualTo("https://example.test/poster");
            });
            assertThat(service.getSeats(normal)).hasSize(1);
            assertThrows(EntityNotFoundException.class, () -> service.getSeats(real));
            var context = SecurityContextHolder.createEmptyContext();
            context.setAuthentication(UsernamePasswordAuthenticationToken.unauthenticated(
                    AuthenticatedUser.fromClaims(owner, "owner@example.test", "USER"), null));
            SecurityContextHolder.setContext(context);
            try {
                assertThrows(EntityNotFoundException.class, () -> service.getSeats(real));
            } finally {
                SecurityContextHolder.clearContext();
            }
        }

        private long normalConcert(String title, String artist, int day) {
            return db.queryForObject("""
                    INSERT INTO concerts (title, artist, venue, concert_date, total_seats, available_seats,
                                          price, image_url, status, created_at, updated_at)
                    VALUES (?, ?, 'Venue', ?, 1, 1, 1000, 'https://example.test/poster', 'AVAILABLE', now(), now())
                    RETURNING id
                    """, Long.class, title, artist, LocalDateTime.of(2027, 2, day, 19, 0));
        }
    }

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
