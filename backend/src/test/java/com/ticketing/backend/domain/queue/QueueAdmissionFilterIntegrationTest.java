package com.ticketing.backend.domain.queue;


import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.entity.*;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueEnterResponse;
import com.ticketing.backend.domain.queue.dto.QueueTokenResponse;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;

import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

public class QueueAdmissionFilterIntegrationTest extends IntegrationTestSupport {

    @Autowired
    MockMvc mockMvc;
    @Autowired
    ObjectMapper objectMapper;
    @Autowired
    JwtUtil jwtUtil;
    @Autowired
    QueueService queueService;
    @Autowired
    QueueAdmissionScheduler queueAdmissionScheduler;
    @Autowired
    ConcertRepository concertRepository;
    @Autowired
    StringRedisTemplate redisTemplate;
    @Autowired
    UserRepository userRepository;
    @Autowired
    SeatRepository seatRepository;
    @Autowired
    BookingRepository bookingRepository;

    @Test
    @DisplayName("다른 콘서트의 Queue Token으로 예매하면 컨트롤러가 403으로 차단한다")
    void bookingWithQueueTokenForDifferentConcertIsForbidden() throws Exception {
        Concert tokenConcert = createConcert();
        Concert requestConcert = createConcert();

        Long userId = 3L;
        Authentication authentication = authentication(userId);

        QueueEnterResponse entered = queueService.enter(
                authentication,
                new QueueEnterRequest(tokenConcert.getId())
        );

        queueAdmissionScheduler.processQueues();

        QueueTokenResponse queueToken = queueService.issueToken(
                authentication,
                entered.uuid()
        );

        String accessToken = jwtUtil.createAccessToken(
                userId,
                "user3@test.com",
                UserRole.USER.name()
        );

        long bookingCountBefore = bookingRepository.count();

        mockMvc.perform(post("/api/bookings")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .header("X-Queue-Token", queueToken.token())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(requestConcert.getId(), 1L)
                        )))
                .andExpect(status().isForbidden());

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(queueToken.token())
        )).isTrue();

        assertThat(bookingRepository.count()).isEqualTo(bookingCountBefore);

    }

    @Test
    @DisplayName("유효한 Queue Token으로 예매하면 권한을 한 번 소비하고 예매를 생성한다")
    void bookingWithValidQueueTokenSucceedsAndConsumesAdmission() throws Exception{
        User user = userRepository.save(
                User.builder()
                        .email("queue-booking-user@test.com")
                        .password("encoded-password")
                        .name("예매 테스트 사용자")
                        .role(UserRole.USER)
                        .build()
        );

        Concert concert = createConcert();

        Seat seat = seatRepository.save(
                Seat.builder()
                        .concert(concert)
                        .section("A")
                        .seatRow("1")
                        .seatNumber(1)
                        .grade(SeatGrade.R)
                        .price(100000)
                        .build()
        );

        Authentication authentication = authentication(user.getId());

        QueueEnterResponse entered = queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        queueAdmissionScheduler.processQueues();

        QueueTokenResponse queueTokenResponse = queueService.issueToken(
                authentication,
                entered.uuid()
        );

        String accessToken = jwtUtil.createAccessToken(
                user.getId(),
                user.getEmail(),
                user.getRole().name()
        );

        mockMvc.perform(post("/api/bookings")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .header("X-Queue-Token", queueTokenResponse.token())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(concert.getId(), seat.getId())
                        )))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.userId").value(user.getId()));

        assertThat(bookingRepository.count()).isEqualTo(1);

        Seat bookedSeat = seatRepository.findById(seat.getId())
                .orElseThrow();

        assertThat(bookedSeat.getStatus()).isEqualTo(SeatStatus.SOLD);

        Concert bookedConcert = concertRepository.findById(concert.getId())
                .orElseThrow();

        assertThat(bookedConcert.getAvailableSeats()).isEqualTo(9);

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(queueTokenResponse.token())
        )).isFalse();

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                entered.uuid().toString()
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.session(entered.uuid())
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.userConcertSession(user.getId(), concert.getId())
        )).isFalse();

        mockMvc.perform(post("/api/bookings")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .header("X-Queue-Token", queueTokenResponse.token())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(concert.getId(), seat.getId())
                        )))
                .andExpect(status().isForbidden());

        assertThat(bookingRepository.count()).isEqualTo(1);
    }

    @Test
    @DisplayName("Queue Token 없이 예매하면 입장 필터가 403으로 차단한다")
    void bookingWithoutQueueTokenIsForbidden() throws Exception {
        Concert concert = createConcert();
        queueService.enter(authentication(2L), new QueueEnterRequest(concert.getId()));
        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(post("/api/bookings")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(concert.getId(), 1L)
                        )))
                .andExpect(status().isForbidden());
    }

    @Test
    @DisplayName("대기열이 필요 없는 콘서트는 Queue Token 없이도 예매할 수 있다")
    void bookingWithoutQueueTokenSucceedsWhenQueueIsNotRequired() throws Exception {
        User user = userRepository.save(
                User.builder()
                        .email("direct-booking-user@test.com")
                        .password("encoded-password")
                        .name("일반 예매 사용자")
                        .role(UserRole.USER)
                        .build()
        );
        Concert concert = createConcert();
        Seat seat = seatRepository.save(
                Seat.builder()
                        .concert(concert)
                        .section("A")
                        .seatRow("1")
                        .seatNumber(1)
                        .grade(SeatGrade.R)
                        .price(100000)
                        .build()
        );
        String accessToken = jwtUtil.createAccessToken(
                user.getId(),
                user.getEmail(),
                user.getRole().name()
        );

        mockMvc.perform(post("/api/bookings")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(concert.getId(), seat.getId())
                        )))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.userId").value(user.getId()));

        assertThat(bookingRepository.count()).isEqualTo(1);
        assertThat(seatRepository.findById(seat.getId()).orElseThrow().getStatus())
                .isEqualTo(SeatStatus.SOLD);
    }

    @Test
    @DisplayName("유효하지 않은 Queue Token으로 예매하면 입장 필터가 403으로 차단한다")
    void bookingWithInvalidQueueTokenIsForbidden() throws Exception {
        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(post("/api/bookings")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .header("X-Queue-Token", "invalid-token")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(1L, 1L)
                        )))
                .andExpect(status().isForbidden());
    }

    @Test
    @DisplayName("다른 사용자의 Queue Token으로 예매하면 입장 필터가 403으로 차단한다")
    void bookingWithOtherUsersQueueTokenIsForbidden() throws Exception {
        Long ownerUserId = 1L;
        Long otherUserId = 2L;

        Concert concert = createConcert();
        Authentication ownerAuthentication = authentication(ownerUserId);

        QueueEnterResponse entered = queueService.enter(
                ownerAuthentication,
                new QueueEnterRequest(concert.getId()));

        queueAdmissionScheduler.processQueues();

        QueueTokenResponse ownerToken = queueService.issueToken(
                ownerAuthentication,
                entered.uuid()
        );

        String otherUserAccessToken = jwtUtil.createAccessToken(
                otherUserId,
                "user2@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(post("/api/bookings")
                        .header(
                                HttpHeaders.AUTHORIZATION,
                                "Bearer " + otherUserAccessToken
                        )
                        .header("X-Queue-Token", ownerToken.token())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new BookingCreateRequest(concert.getId(), 1L)
                        )))
                .andExpect(status().isForbidden());

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(ownerToken.token())
        )).isTrue();
    }


    private Concert createConcert(){
        return concertRepository.save(
                Concert.builder()
                        .title("테스트 콘서트")
                        .artist("테스트 아티스트")
                        .venue("테스트 공연장")
                        .concertDate(LocalDateTime.now().plusDays(1))
                        .totalSeats(10)
                        .availableSeats(10)
                        .price(10000)
                        .status(ConcertStatus.AVAILABLE)
                        .build()
        );
    }

    private Authentication authentication(Long userId) {
        User user = User.builder()
                .email("user" + userId + "@test.com")
                .password("encoded-password")
                .name("테스트 사용자")
                .role(UserRole.USER)
                .build();

        ReflectionTestUtils.setField(user, "id", userId);
        AuthenticatedUser principal = AuthenticatedUser.from(user);

        return new UsernamePasswordAuthenticationToken(
                principal,
                null,
                principal.getAuthorities());
    }

}
