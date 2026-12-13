package com.ticketing.backend.domain.real.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.ticketing.backend.domain.real.PublicRoundTestSupport;
import com.ticketing.backend.domain.real.service.RealRoundService;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.TestPropertySource;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Optional;

import static org.hamcrest.Matchers.nullValue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class RealRoundControllerTest extends PublicRoundTestSupport {

    private long user;

    @BeforeEach
    void createMember() {
        user = createUser("round-member@example.test");
    }

    @Test
    @DisplayName("delegates public round requests to the service without a separate feature check")
    void delegatesFeatureEnforcement() {
        var rounds = mock(RealRoundService.class);
        var principal = mock(AuthenticatedUser.class);
        when(principal.getId()).thenReturn(1L);
        when(rounds.next(1L)).thenReturn(Optional.empty());
        when(rounds.lastRanking(1L, 5)).thenReturn(Optional.empty());
        var controller = new RealRoundController(rounds);

        controller.next(principal);
        controller.join(principal, 2L);
        controller.ranking(principal, 2L, "4");
        controller.lastRanking(principal, null);

        verify(rounds).next(1L);
        verify(rounds).join(2L, 1L);
        verify(rounds).ranking(2L, 1L, 4);
        verify(rounds).lastRanking(1L, 5);
        verifyNoMoreInteractions(rounds);
    }

    @Nested
    @DisplayName("UIR-ROUND-01")
    @TestPropertySource(properties = "real.public.enabled=false")
    class Disabled {
        @Test
        @DisplayName("UIR-ROUND-01 returns 404 from public round endpoints when disabled")
        void disabled() throws Exception {
            for (var request : List.of(get(ROUNDS + "/next"), post(ROUNDS + "/1/join"),
                    get(ROUNDS + "/1/ranking"), get(ROUNDS + "/last/ranking"))) {
                mvc.perform(request).andExpect(status().isNotFound());
                mvc.perform(as(request, user)).andExpect(status().isNotFound());
            }
            var round = publicRound(user, Instant.now().plusSeconds(60));
            long roundId = round.get("roomId").asLong();
            long concert = round.get("concertId").asLong();
            participant(roundId, user);
            for (String path : List.of(ROOMS + "/" + roundId, ROOMS + "/" + roundId + "/result",
                    "/api/concerts/" + concert, "/api/concerts/" + concert + "/seats")) {
                mvc.perform(as(get(path), user)).andExpect(status().isNotFound());
            }
            mvc.perform(as(post("/api/queue/enter").contentType("application/json").content("""
                    {"concertId":%d,"clientId":"disabled"}
                    """.formatted(concert)), user)).andExpect(status().isNotFound());
        }
    }

    @Nested
    @DisplayName("UIR-ROUND-03")
    class Participation {
        @Test
        @DisplayName("UIR-ROUND-03 returns the next non-closed round with briefing and participation fields")
        void next() throws Exception {
            Instant now = Instant.now().truncatedTo(ChronoUnit.SECONDS);
            long active = publicRound(user, now.minusSeconds(100)).get("roomId").asLong();
            open(active, 0);
            Instant opens = now.plusSeconds(100);
            long waiting = publicRound(user, opens).get("roomId").asLong();
            participant(waiting, user);
            mvc.perform(as(get(ROUNDS + "/next"), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.roundId").value(waiting))
                    .andExpect(jsonPath("$.data.status").value("WAITING"))
                    .andExpect(jsonPath("$.data.openAt").value(opens.toString()))
                    .andExpect(jsonPath("$.data.briefing.templateId").value("last-train"))
                    .andExpect(jsonPath("$.data.briefing.seats").value(500))
                    .andExpect(jsonPath("$.data.briefing.competitors").value(10000))
                    .andExpect(jsonPath("$.data.joinedCount").value(1))
                    .andExpect(jsonPath("$.data.joined").value(true));
        }

        @Test
        @DisplayName("UIR-ROUND-03 returns 204 when no round is available")
        void nextEmpty() throws Exception {
            mvc.perform(as(get(ROUNDS + "/next"), user)).andExpect(status().isNoContent());
        }

        @Test
        @DisplayName("UIR-ROUND-03 requires login and rejects joining at open or after closure")
        void joinClosed() throws Exception {
            String path = ROUNDS + "/" + publicRound(user, Instant.now().minusSeconds(1)).get("roomId").asLong()
                    + "/join";
            mvc.perform(post(path)).andExpect(status().isUnauthorized());
            mvc.perform(as(post(path), user)).andExpect(status().isConflict())
                    .andExpect(jsonPath("$.code").value("REAL_ROUND_JOIN_CLOSED"));
            long id = db.queryForObject("SELECT id FROM real_rooms", Long.class);
            open(id, 0);
            mvc.perform(as(post(path), user)).andExpect(status().isConflict())
                    .andExpect(jsonPath("$.code").value("REAL_ROUND_JOIN_CLOSED"));
            db.update("UPDATE real_rooms SET status = 'CLOSED'");
            mvc.perform(as(post(path), user)).andExpect(status().isGone())
                    .andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));
        }

        @Test
        @DisplayName("UIR-ROUND-03 joins once before open without blocking personal room creation")
        void joinOnce() throws Exception {
            JsonNode round = publicRound(user, Instant.now().plusSeconds(60));
            long id = round.get("roomId").asLong();
            long concert = round.get("concertId").asLong();
            for (String path : List.of(ROOMS + "/" + id, ROOMS + "/" + id + "/result",
                    "/api/concerts/" + concert, "/api/concerts/" + concert + "/seats")) {
                mvc.perform(as(get(path), user)).andExpect(status().isNotFound());
            }
            for (int i = 0; i < 2; i++) {
                mvc.perform(as(post(ROUNDS + "/" + id + "/join"), user)).andExpect(status().isOk())
                        .andExpect(jsonPath("$.data.joined").value(true))
                        .andExpect(jsonPath("$.data.joinedCount").value(1));
            }
            mvc.perform(as(get(ROOMS + "/" + id), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.mode").value("PUBLIC"));
            mvc.perform(as(get(ROOMS + "/" + id + "/result"), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.mode").value("PUBLIC"))
                    .andExpect(jsonPath("$.data.clickMs").value(nullValue()));
            mvc.perform(as(get("/api/concerts/" + concert), user)).andExpect(status().isOk());
            mvc.perform(as(get("/api/concerts/" + concert + "/seats"), user)).andExpect(status().isOk());
            createRoom(user);
        }
    }

    @Nested
    @DisplayName("UIR-ROUND-04")
    class Rankings {
        @Test
        @DisplayName("UIR-ROUND-04 returns the ranking JSON and defaults limit to five")
        void defaultLimit() throws Exception {
            Instant opens = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(10);
            JsonNode room = publicRound(user, opens);
            long id = room.get("roomId").asLong();
            long concert = room.get("concertId").asLong();
            for (int i = 1; i <= 6; i++) {
                long participant = i == 6 ? user : createUser("ranked" + i + "@example.test");
                participant(id, participant);
                secure(id, participant, concert, opens, i, i * 100);
            }
            open(id, 6);
            mvc.perform(as(get(ROUNDS + "/" + id + "/ranking"), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.items.length()").value(5))
                    .andExpect(jsonPath("$.data.items[0].nickname").value("Test Member"))
                    .andExpect(jsonPath("$.data.securedCount").value(6))
                    .andExpect(jsonPath("$.data.realCount").value(6))
                    .andExpect(jsonPath("$.data.me.rank").value(6))
                    .andExpect(jsonPath("$.data.me.clickMs").value(6))
                    .andExpect(jsonPath("$.data.me.totalMs").value(600));
            for (String limit : List.of("0", "-1", "1.5", "invalid", "")) {
                mvc.perform(as(get(ROUNDS + "/" + id + "/ranking").param("limit", limit), user))
                        .andExpect(status().isBadRequest());
            }
        }

        @Test
        @DisplayName("returns the last closed round ranking or 204")
        void lastClosed() throws Exception {
            String path = ROUNDS + "/last/ranking";
            Instant opens = Instant.now().minusSeconds(20);
            long old = publicRound(user, opens.minusSeconds(10)).get("roomId").asLong();
            JsonNode newest = publicRound(user, opens);
            long id = newest.get("roomId").asLong();
            long current = publicRound(user, opens.plusSeconds(10)).get("roomId").asLong();
            open(current, 0);
            mvc.perform(as(get(path), user)).andExpect(status().isNoContent());
            participant(id, user);
            secure(id, user, newest.get("concertId").asLong(), opens, 10, 1000);
            open(id, 1);
            db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id IN (?, ?)", old, id);
            mvc.perform(as(get(path), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.realCount").value(1))
                    .andExpect(jsonPath("$.data.securedCount").value(1))
                    .andExpect(jsonPath("$.data.me.rank").value(1));
        }
    }
}
