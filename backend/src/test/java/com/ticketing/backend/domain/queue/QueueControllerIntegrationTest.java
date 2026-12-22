package com.ticketing.backend.domain.queue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueExitRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.time.Instant;
import java.time.LocalDateTime;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

public class QueueControllerIntegrationTest extends IntegrationTestSupport {
    private static final String OWNER_CLIENT_ID = "owner-tab";
    private static final String OTHER_CLIENT_ID = "other-tab";
    @Autowired
    private StringRedisTemplate redisTemplate;
    @Autowired
    private ConcertRepository concertRepository;
    @Autowired
    private JwtUtil jwtUtil;
    @Autowired
    private MockMvc mockMvc;
    @Autowired
    private ObjectMapper objectMapper;
    @Autowired
    private QueueAdmissionScheduler queueAdmissionScheduler;
    @Autowired
    private QueueProperties queueProperties;

    @Test
    @DisplayName("인증된 사용자가 큐 입장을 요청하면 WAITING 세션과 초기 순번을 반환한다")
    void enterQueueReturnsWaitingSession() throws Exception {
        Concert concert = createConcert();

        Long userId = 1L;
        String accessToken = jwtUtil.createAccessToken(
                userId,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult queueEntryResult = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(queueEntryResult);

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()), sessionUuid
        )).isEqualTo(0L);
    }

    @Test
    @DisplayName("같은 계정의 다른 탭이 enter해도 기존 WAITING 세션을 재사용한다")
    void duplicateEnterReusesWaitingSessionForOtherTab() throws Exception {
        Concert concert = createConcert();
        String accessToken = jwtUtil.createAccessToken(1L, "user1@test.com", UserRole.USER.name());

        MvcResult firstEntry = requestQueueEntry(accessToken, concert.getId(), OWNER_CLIENT_ID);
        String firstUuid = extractSessionUuid(firstEntry);

        MvcResult secondEntry = mockMvc.perform(post("/api/queue/enter")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new QueueEnterRequest(concert.getId(), OTHER_CLIENT_ID)
                        )))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.uuid").value(firstUuid))
                .andExpect(jsonPath("$.data.status").value("WAITING"))
                .andExpect(jsonPath("$.data.reused").value(true))
                .andExpect(jsonPath("$.data.owner").value(false))
                .andReturn();

        assertThat(extractSessionUuid(secondEntry)).isEqualTo(firstUuid);
        assertThat(redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
    }

    @Test
    @DisplayName("큐 이탈 요청이 성공하면 세션과 대기열 상태를 정리한다")
    void exitQueueRemovesSessionAndWaitingMembership() throws Exception {
        Concert concert = createConcert();

        Long userId = 1L;
        String accessToken = jwtUtil.createAccessToken(
                userId,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult queueEntryResult = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(queueEntryResult);

        mockMvc.perform(post("/api/queue/exit")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new QueueExitRequest(UUID.fromString(sessionUuid))
                        )))
                .andExpect(status().isNoContent());

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.session(UUID.fromString(sessionUuid))
        )).isFalse();

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()), sessionUuid
        )).isNull();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.userConcertSession(userId, concert.getId())
        )).isFalse();

    }

    @Test
    @DisplayName("UIR-REAL-12 READY 세션의 입장 토큰과 UTC 만료 시각을 반환한다")
    void issueTokenForReadySessionReturnsAdmissionToken() throws Exception {
        Concert concert = createConcert();
        Long userId = 1L;

        String accessToken = jwtUtil.createAccessToken(
                userId,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult queueEntryResult = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(queueEntryResult);

        // 수정: 통합 테스트에서는 자동 Scheduler가 꺼져 있으므로 READY 전환을 명시적으로 실행한다.
        queueAdmissionScheduler.processQueues();

        MvcResult tokenResponseResult = mockMvc.perform(get("/api/queue/token/{uuid}", sessionUuid)
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                .header("X-Queue-Client-Id", OWNER_CLIENT_ID))
                // 수정: GET /token은 새 리소스를 생성하는 endpoint가 아니므로 200 OK가 계약이다.
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.token").isNotEmpty())
                .andExpect(jsonPath("$.data.concertId").value(concert.getId()))
                .andExpect(jsonPath("$.data.expiresAt").isNotEmpty())
                .andReturn();

        JsonNode tokenResponse = objectMapper.readTree(
                tokenResponseResult.getResponse().getContentAsString()
        );
        String admissionToken = tokenResponse.at("/data/token").asText();
        Instant readyAt = Instant.parse((String) redisTemplate.opsForHash().get(
                QueueRedisKeys.session(UUID.fromString(sessionUuid)), "readyAt"));
        assertThat(tokenResponse.at("/data/expiresAt").asText())
                .isEqualTo(readyAt.plusSeconds(queueProperties.readyTtlSeconds()).toString());

        // 수정: Redis key 문자열 자체가 아니라 해당 key에 저장된 세션 UUID 값을 검증한다.
        assertThat(redisTemplate.opsForValue().get(
                QueueRedisKeys.token(admissionToken)
        )).isEqualTo(sessionUuid);
    }

    @Test
    @DisplayName("WAITING 세션의 입장 토큰 요청은 409로 거절한다")
    void issueTokenForWaitingSessionIsRejected() throws Exception {
        Concert concert = createConcert();

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );
        MvcResult queueEntryResult = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(queueEntryResult);

        mockMvc.perform(get("/api/queue/token/{uuid}", sessionUuid)
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .header("X-Queue-Client-Id", OWNER_CLIENT_ID))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").isNotEmpty());

        assertThat(redisTemplate.opsForHash().get(
                QueueRedisKeys.session(UUID.fromString(sessionUuid)), "admissionToken")
        ).isNull();
    }

    @Test
    @DisplayName("다른 사용자는 큐 세션의 입장 토큰을 요청할 수 없다")
    void issueTokenForOtherUsersSessionIsForbidden() throws Exception {
        Concert concert = createConcert();

        Long ownerUserId = 1L;
        String ownerAccessToken = jwtUtil.createAccessToken(
                ownerUserId,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult ownerResult = requestQueueEntry(ownerAccessToken, concert.getId());
        String sessionUuid = extractSessionUuid(ownerResult);


        Long otherUserId = 2L;
        String otherAccessToken = jwtUtil.createAccessToken(
                otherUserId,
                "user2@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(get("/api/queue/token/{uuid}", sessionUuid)
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + otherAccessToken)
                        .header("X-Queue-Client-Id", OTHER_CLIENT_ID))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").isNotEmpty());

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()), sessionUuid
        )).isEqualTo(0L);
        assertThat(redisTemplate.hasKey(QueueRedisKeys.session(UUID.fromString(sessionUuid)))).isTrue();
    }

    @Test
    @DisplayName("다른 사용자는 큐 세션을 이탈시킬 수 없다")
    void exitOtherUsersQueueSessionIsForbidden() throws Exception {
        Concert concert = createConcert();

        Long ownerUserId = 1L;
        String ownerAccessToken = jwtUtil.createAccessToken(
                ownerUserId,
                "user1@test.com",
                UserRole.USER.name());

        MvcResult result = requestQueueEntry(ownerAccessToken, concert.getId());
        String sessionUuid = extractSessionUuid(result);
        Long otherUserId = 2L;
        String otherAccessToken = jwtUtil.createAccessToken(
                otherUserId,
                "user2@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(post("/api/queue/exit")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + otherAccessToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(new QueueExitRequest(UUID.fromString(sessionUuid)))))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").isNotEmpty());

        assertThat(redisTemplate.hasKey(QueueRedisKeys.session(UUID.fromString(sessionUuid)))).isTrue();
        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),sessionUuid
        )).isEqualTo(0L);
        assertThat(redisTemplate.opsForValue().get(
                QueueRedisKeys.userConcertSession(ownerUserId, concert.getId())
        )).isEqualTo(sessionUuid);
    }

    @Test
    @DisplayName("SSE 상태 조회는 query JWT로 인증할 수 있다.")
    void queueStatusAcceptsQueryJwtForEventSource() throws Exception {
        Concert concert = createConcert();

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );
        MvcResult result = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(result);

        mockMvc.perform(get("/api/queue/status/{uuid}", sessionUuid)
                        .queryParam("token", accessToken))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM))
                .andExpect(request().asyncStarted());
    }

    @Test
    @DisplayName("종료된 큐 세션으로 늦게 도착한 SSE 요청은 JSON 예외 대신 404로 종료한다")
    void queueStatusReturnsNotFoundWithoutErrorBodyForDeletedSession() throws Exception {
        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        mockMvc.perform(get("/api/queue/status/{uuid}", UUID.randomUUID())
                        .queryParam("token", accessToken)
                        .accept(MediaType.TEXT_EVENT_STREAM))
                .andExpect(status().isNotFound())
                .andExpect(content().string(""));
    }

    @Test
    @DisplayName("SSE 상태 조회 외 end point는 query JWT로 인증할 수 없다")
    void queueTokenEndpointRejectsQueryJwt() throws Exception {
        Concert concert = createConcert();
        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult result = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(result);

        SecurityContextHolder.clearContext();
        mockMvc.perform(get("/api/queue/token/{uuid}", sessionUuid)
                        .queryParam("token", accessToken))
                .andExpect(status().isUnauthorized());
    }

    @Test
    @DisplayName("큐 상태 snapshot 조회는 현재 상태를 JSON으로 반환한다")
    void queueStatusSnapshotReturnsCurrentStatusAsJson() throws Exception {
        Concert concert = createConcert();
        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );
        String sessionUuid = extractSessionUuid(requestQueueEntry(accessToken, concert.getId()));

        mockMvc.perform(get("/api/queue/status/{uuid}/snapshot", sessionUuid)
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.uuid").value(sessionUuid))
                .andExpect(jsonPath("$.data.status").value("WAITING"))
                .andExpect(jsonPath("$.data.position").value(1))
                .andExpect(jsonPath("$.data.totalWaiting").value(1));
    }

    @Test
    @DisplayName("SSE 상태 조회에 연결하면 현재 WAITING 상태를 즉시 전송한다")
    void queueStatusStreamSendsCurrentWaitingStatusOnConnect() throws Exception {
        Concert concert = createConcert();

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );
        MvcResult result = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(result);

        MvcResult sseResult = mockMvc.perform(
                        get("/api/queue/status/{uuid}", sessionUuid)
                                .queryParam("token", accessToken)
                                .accept(MediaType.TEXT_EVENT_STREAM)
                ).andExpect(status().isOk())
                .andExpect(request().asyncStarted())
                .andReturn();

        assertThat(sseResult.getResponse().getContentAsString())
                .contains("WAITING")
                .contains(sessionUuid);
    }

    @Test
    @DisplayName("대기 세션이 READY가 되면 SSE로 READY 상태를 전송한다")
    void queueStatusStreamSendsReadyStatusWhenAdmitted() throws Exception {
        Concert concert = createConcert();

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult response = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(response);

        MvcResult sseResult = mockMvc.perform(
                        get("/api/queue/status/{uuid}", sessionUuid)
                                .queryParam("token", accessToken)
                                .accept(MediaType.TEXT_EVENT_STREAM)
                ).andExpect(status().isOk())
                .andExpect(request().asyncStarted())
                .andReturn();

        queueAdmissionScheduler.processQueues();

        String streamBody = sseResult.getResponse().getContentAsString();

        assertThat(streamBody)
                .contains(sessionUuid)
                .contains("WAITING")
                .contains("READY");
    }

    @Test
    @DisplayName("대기 세션이 만료되면 SSE로 EXPIRED 상태를 전송한다")
    void queueStatusStreamSendsExpiredStatusWhenSessionExpires() throws Exception {
        Concert concert = createConcert();

        String accessToken = jwtUtil.createAccessToken(
                1L,
                "user1@test.com",
                UserRole.USER.name()
        );

        MvcResult response = requestQueueEntry(accessToken, concert.getId());
        String sessionUuid = extractSessionUuid(response);

        MvcResult sseResult = mockMvc.perform(
                        get("/api/queue/status/{uuid}", sessionUuid)
                                .queryParam("token", accessToken)
                                .accept(MediaType.TEXT_EVENT_STREAM)
                ).andExpect(status().isOk())
                .andExpect(request().asyncStarted())
                .andReturn();

        // WAITING 세션 만료는 session HASH의 createdAt을 기준으로 판단한다.
        redisTemplate.opsForHash().put(
                QueueRedisKeys.session(UUID.fromString(sessionUuid)),
                "createdAt",
                Instant.now()
                        .minusSeconds(queueProperties.waitingTtlSeconds() + 1)
                        .toString()
                );
        redisTemplate.opsForZSet().add(
                QueueRedisKeys.waitingExpiration(concert.getId()),
                sessionUuid,
                Instant.now().minusSeconds(1).toEpochMilli()
        );

        queueAdmissionScheduler.processQueues();

        assertThat(sseResult.getResponse().getContentAsString())
                .contains(sessionUuid)
                .contains("WAITING")
                .contains("EXPIRED");
    }

    @Test
    @DisplayName("READY 세션은 owner가 아닌 탭에서 입장 토큰을 발급할 수 없다")
    void nonOwnerTabCannotIssueTokenForReadySession() throws Exception {
        Concert concert = createConcert();
        String accessToken = jwtUtil.createAccessToken(1L, "user1@test.com", UserRole.USER.name());
        String sessionUuid = extractSessionUuid(requestQueueEntry(accessToken, concert.getId(), OWNER_CLIENT_ID));
        queueAdmissionScheduler.processQueues();

        mockMvc.perform(get("/api/queue/token/{uuid}", sessionUuid)
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .header("X-Queue-Client-Id", OTHER_CLIENT_ID))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.success").value(false));
    }

    @Test
    void snapshotRequiresBearerHeaderEvenWhenQueryAccessTokenIsValid() throws Exception {
        Concert concert = createConcert();
        String accessToken = jwtUtil.createAccessToken(1L, "snapshot@example.test", UserRole.USER.name());
        String uuid = extractSessionUuid(requestQueueEntry(accessToken, concert.getId()));

        mockMvc.perform(get("/api/queue/status/{uuid}/snapshot", uuid).param("token", accessToken))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.success").value(false));
        mockMvc.perform(get("/api/queue/status/{uuid}/snapshot", uuid)
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.uuid").value(uuid));
    }

    private MvcResult requestQueueEntry(String accessToken, Long concertId) throws Exception {
        return requestQueueEntry(accessToken, concertId, OWNER_CLIENT_ID);
    }

    private MvcResult requestQueueEntry(String accessToken, Long concertId, String clientId) throws Exception {
        return mockMvc.perform(post("/api/queue/enter")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(new QueueEnterRequest(concertId, clientId))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.uuid").isNotEmpty())
                .andExpect(jsonPath("$.data.position").value(1))
                .andExpect(jsonPath("$.data.totalWaiting").value(1))
                .andExpect(jsonPath("$.data.estimatedWaitSeconds").isNumber())
                .andExpect(jsonPath("$.data.status").value("WAITING"))
                .andExpect(jsonPath("$.data.reused").value(false))
                .andExpect(jsonPath("$.data.owner").value(true))
                .andReturn();
    }

    private String extractSessionUuid(MvcResult queueEntryResult) throws Exception {
        JsonNode queueEntryResponse = objectMapper.readTree(
                queueEntryResult.getResponse().getContentAsString()
        );
        return queueEntryResponse.at("/data/uuid").asText();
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

}
