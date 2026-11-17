package com.ticketing.backend.domain.queue;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.dto.*;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

import java.time.LocalDateTime;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class QueueOwnershipHttpIntegrationTest extends IntegrationTestSupport {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired JwtUtil jwt;
    @Autowired QueueService queues;
    @Autowired QueueAdmissionScheduler scheduler;
    @Autowired QueueAdmissionService admissions;
    @Autowired ConcertRepository concerts;
    @Autowired org.springframework.data.redis.core.StringRedisTemplate redis;

    @Test
    void replaceReturnsCreatedAndRevokesPreviousReadyPermission() throws Exception {
        Concert concert = concert();
        QueueEnterResponse entry = enter(concert);
        scheduler.processQueues();
        QueueTokenResponse old = queues.issueToken(auth(1L), entry.uuid(), "owner");
        var response = postAs("replace", new QueueReplaceRequest(entry.uuid(), concert.getId(), "next"), 1L)
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.status").value("WAITING"))
                .andExpect(jsonPath("$.data.ownerClientId").value("next"))
                .andExpect(jsonPath("$.data.owner").value(true)).andReturn();
        UUID replacement = UUID.fromString(mapper.readTree(response.getResponse().getContentAsString()).at("/data/uuid").asText());
        assertThat(replacement).isNotEqualTo(entry.uuid());
        assertThat(redis.hasKey(QueueRedisKeys.token(old.token()))).isFalse();
        assertThat(redis.hasKey(QueueRedisKeys.session(entry.uuid()))).isFalse();
        assertThat(redis.opsForValue().get(QueueRedisKeys.userConcertSession(1L, concert.getId())))
                .isEqualTo(replacement.toString());
        assertThat(redis.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
    }

    @Test
    void takeoverReturnsReadyWithNewOwnerAndRevokesOldToken() throws Exception {
        Concert concert = concert();
        QueueEnterResponse entry = enter(concert);
        scheduler.processQueues();
        QueueTokenResponse old = queues.issueToken(auth(1L), entry.uuid(), "owner");
        postAs("takeover", new QueueTakeoverRequest(entry.uuid(), "next"), 1L)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.uuid").value(entry.uuid().toString()))
                .andExpect(jsonPath("$.data.status").value("READY"))
                .andExpect(jsonPath("$.data.ownerClientId").value("next"));
        assertThat(redis.hasKey(QueueRedisKeys.token(old.token()))).isFalse();
        assertThat(queues.issueToken(auth(1L), entry.uuid(), "next").token()).isNotBlank();
    }

    @Test
    void otherUserCannotReplaceOrTakeOverAndOriginalSessionIsPreserved() throws Exception {
        Concert concert = concert();
        QueueEnterResponse entry = enter(concert);
        postAs("replace", new QueueReplaceRequest(entry.uuid(), concert.getId(), "next"), 2L)
                .andExpect(status().isForbidden());
        postAs("takeover", new QueueTakeoverRequest(entry.uuid(), "next"), 2L)
                .andExpect(status().isForbidden());
        assertThat(redis.opsForHash().get(QueueRedisKeys.session(entry.uuid()), "ownerClientId")).isEqualTo("owner");
        assertThat(redis.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
    }

    @Test
    void replaceRejectsDifferentConcertWithoutDeletingOriginal() throws Exception {
        Concert concert = concert();
        QueueEnterResponse entry = enter(concert);
        postAs("replace", new QueueReplaceRequest(entry.uuid(), concert().getId(), "next"), 1L)
                .andExpect(status().isForbidden());
        assertThat(redis.hasKey(QueueRedisKeys.session(entry.uuid()))).isTrue();
    }

    @Test
    void inFlightBookingBlocksReplaceAndTakeoverWithoutRevokingToken() throws Exception {
        Concert concert = concert();
        QueueEnterResponse entry = enter(concert);
        scheduler.processQueues();
        QueueTokenResponse token = queues.issueToken(auth(1L), entry.uuid(), "owner");
        QueueAdmission admission = admissions.validate(token.token(), 1L);
        try {
            postAs("replace", new QueueReplaceRequest(entry.uuid(), concert.getId(), "next"), 1L)
                    .andExpect(status().isConflict());
            postAs("takeover", new QueueTakeoverRequest(entry.uuid(), "next"), 1L)
                    .andExpect(status().isConflict());
            assertThat(redis.hasKey(QueueRedisKeys.token(token.token()))).isTrue();
            assertThat(redis.hasKey(QueueRedisKeys.admissionClaim(token.token()))).isTrue();
            assertThat(redis.opsForHash().get(QueueRedisKeys.session(entry.uuid()), "ownerClientId")).isEqualTo("owner");
        } finally {
            admissions.releaseAdmissionClaim(admission);
        }
    }

    @Test
    void invalidOwnershipRequestsReturnBadRequestWithoutCreatingSessions() throws Exception {
        UUID uuid = UUID.randomUUID();
        Object[][] cases = {
                {"replace", new QueueReplaceRequest(null, 1L, "next")},
                {"replace", new QueueReplaceRequest(uuid, 0L, "next")},
                {"replace", new QueueReplaceRequest(uuid, 1L, " ")},
                {"replace", new QueueReplaceRequest(uuid, 1L, "x".repeat(101))},
                {"takeover", new QueueTakeoverRequest(null, "next")},
                {"takeover", new QueueTakeoverRequest(uuid, " ")},
                {"takeover", new QueueTakeoverRequest(uuid, "x".repeat(101))}
        };
        for (Object[] item : cases) {
            postAs((String) item[0], item[1], 1L).andExpect(status().isBadRequest());
        }
        assertThat(redis.keys("queue:session:*")).isEmpty();
    }

    @Test
    void ownershipEndpointsRequireAuthentication() throws Exception {
        UUID uuid = UUID.randomUUID();
        for (String endpoint : new String[]{"replace", "takeover"}) {
            Object body = endpoint.equals("replace") ? new QueueReplaceRequest(uuid, 1L, "next")
                    : new QueueTakeoverRequest(uuid, "next");
            mvc.perform(post("/api/queue/" + endpoint).contentType(MediaType.APPLICATION_JSON)
                            .content(mapper.writeValueAsString(body)))
                    .andExpect(status().isUnauthorized());
        }
    }

    private ResultActions postAs(String endpoint, Object body, Long userId) throws Exception {
        String token = jwt.createAccessToken(userId, "queue-owner@example.test", UserRole.USER.name());
        return mvc.perform(post("/api/queue/" + endpoint)
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(body)));
    }

    private QueueEnterResponse enter(Concert concert) {
        return queues.enter(auth(1L), new QueueEnterRequest(concert.getId(), "owner"));
    }

    private Authentication auth(Long id) {
        AuthenticatedUser user = AuthenticatedUser.fromClaims(id, "queue-owner@example.test", UserRole.USER.name());
        return new UsernamePasswordAuthenticationToken(user, null, user.getAuthorities());
    }

    private Concert concert() {
        return concerts.save(Concert.builder().title("Ownership test").artist("Artist").venue("Venue")
                .concertDate(LocalDateTime.now().plusDays(1)).totalSeats(10).availableSeats(10)
                .price(10000).status(ConcertStatus.AVAILABLE).build());
    }
}
