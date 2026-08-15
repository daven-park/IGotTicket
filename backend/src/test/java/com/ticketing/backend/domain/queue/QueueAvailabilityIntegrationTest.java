package com.ticketing.backend.domain.queue;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;

import java.time.LocalDateTime;
import java.util.UUID;
import java.util.stream.IntStream;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

public class QueueAvailabilityIntegrationTest extends IntegrationTestSupport {
    @Autowired
    private MockMvc mockMvc;
    @Autowired
    private JwtUtil jwtUtil;
    @Autowired
    private ConcertRepository concertRepository;
    @Autowired
    private StringRedisTemplate redisTemplate;
    @Autowired
    private QueueService queueService;
    @Autowired
    private QueueProperties queueProperties;

    @AfterEach
    void clearRedis(){
        redisTemplate.getConnectionFactory()
                .getConnection()
                .serverCommands()
                .flushDb();
    }

    @Test
    @DisplayName("인증없이 콘서트 입장 가능 여부를 조회하면 401을 반환한다")
    void availabilityWithoutAuthenticationIsUnauthorized() throws Exception {
        mockMvc.perform(get("/api/concerts/{concertId}/availability", 1L))
                .andExpect(status().isUnauthorized());
    }

    @Test
    @DisplayName("대기열이 비어 있으면 콘서트 입장 가능 여부를 200으로 반환한다")
    void availabilityWithoutQueueReturnsOk() throws Exception {
        Concert concert = createConcert();

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(get("/api/concerts/{concertId}/availability", concert.getId())
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.queueRequired").value(false));
    }

    @Test
    @DisplayName("대기자가 있으면 콘서트 입장 가능 여부를 429로 반환한다")
    void availabilityWithWaitingSessionReturnsTooManyRequests() throws Exception {
        Concert concert = createConcert();

        Long userId = 1L;
        Authentication authentication = authentication(userId);

        queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        String accessToken = jwtUtil.createAccessToken(
                userId,
                "user1@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(get("/api/concerts/{concertId}/availability", concert.getId())
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken))
                .andExpect(status().isTooManyRequests())
                .andExpect(jsonPath("$.success").value(false));
    }

    @Test
    @DisplayName("활성 입장 세션이 최대 인원에 도달하면 콘서트 입장 가능 여부를 429로 반환한다")
    void availabilityWithFullActiveSessionsReturnsTooManyRequests() throws Exception {
        Concert concert = createConcert();

        String[] activeSessionUuids = IntStream
                .range(0, queueProperties.maxConcurrent())
                .mapToObj(index -> UUID.randomUUID().toString())
                .toArray(String[]::new);

        redisTemplate.opsForSet().add(
                QueueRedisKeys.active(concert.getId()),
                activeSessionUuids
        );

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(get("/api/concerts/{concertId}/availability", concert.getId())
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken))
                .andExpect(status().isTooManyRequests())
                .andExpect(jsonPath("$.success").value(false));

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
