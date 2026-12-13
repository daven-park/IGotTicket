package com.ticketing.backend.domain.points.controller;

import com.ticketing.backend.domain.points.PointsTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.time.Clock;
import java.util.List;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-PT-01")
class PointsControllerTest extends PointsTestSupport {

    @Test
    @DisplayName("UIR-PT-01 returns my ledger balance and KST daily counters")
    void readsBalanceAndKstCounters() throws Exception {
        long owner = createUser("balance@example.test");
        long other = createUser("other@example.test");
        mvc.perform(as(get("/api/points/me"), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.balance").value(0))
                .andExpect(jsonPath("$.data.today.challengeGranted").value(0))
                .andExpect(jsonPath("$.data.today.personalPaidRounds").value(0));

        insertGrant(owner, 20, "CHALLENGE", "previous", MIDNIGHT.minusSeconds(1));
        insertGrant(owner, 30, "CHALLENGE", "current", MIDNIGHT);
        insertGrant(owner, 50, "REAL_PERSONAL", "personal-previous", MIDNIGHT.minusSeconds(1));
        insertGrant(owner, 70, "REAL_PERSONAL", "personal-current", MIDNIGHT);
        insertGrant(owner, 10, "REAL_PUBLIC_JOIN", "joined", MIDNIGHT);
        insertGrant(other, 10, "CHALLENGE", "other", MIDNIGHT);
        time(MIDNIGHT);

        mvc.perform(as(get("/api/points/me"), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.balance").value(180))
                .andExpect(jsonPath("$.data.today.challengeGranted").value(30))
                .andExpect(jsonPath("$.data.today.challengeCap").value(300))
                .andExpect(jsonPath("$.data.today.personalPaidRounds").value(1))
                .andExpect(jsonPath("$.data.today.personalCap").value(5));
    }

    @Test
    @DisplayName("UIR-PT-01 returns my newest grants in the requested history page")
    void readsOwnHistoryInStableOrder() throws Exception {
        long owner = createUser("history@example.test");
        long other = createUser("other@example.test");
        insertGrant(owner, 10, "CHALLENGE", "oldest", MIDNIGHT.minusSeconds(1));
        insertGrant(owner, 50, "REAL_PERSONAL", "tie-first", MIDNIGHT);
        insertGrant(owner, 10, "REAL_PUBLIC_JOIN", "tie-second", MIDNIGHT);
        insertGrant(other, 100, "REAL_PUBLIC_SUCCESS", "other", MIDNIGHT.plusSeconds(1));

        mvc.perform(as(get("/api/points/history"), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.content[0].sourceType").value("REAL_PUBLIC_JOIN"))
                .andExpect(jsonPath("$.data.content[1].sourceType").value("REAL_PERSONAL"))
                .andExpect(jsonPath("$.data.content[2].sourceType").value("CHALLENGE"))
                .andExpect(jsonPath("$.data.content[0].createdAt").value(MIDNIGHT.toString()))
                .andExpect(jsonPath("$.data.size").value(20));
        mvc.perform(as(get("/api/points/history").param("page", "1").param("size", "2"), owner))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.content.length()").value(1))
                .andExpect(jsonPath("$.data.content[0].amount").value(10))
                .andExpect(jsonPath("$.data.content[0].sourceType").value("CHALLENGE"))
                .andExpect(jsonPath("$.data.totalElements").value(3))
                .andExpect(jsonPath("$.data.totalPages").value(2))
                .andExpect(jsonPath("$.data.page").value(1))
                .andExpect(jsonPath("$.data.size").value(2));
        mvc.perform(as(get("/api/points/history").param("page", "2147483647"), owner))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.content").isEmpty());
    }

    @Test
    @DisplayName("UIR-PT-01 rejects unauthenticated points reads and invalid history pagination")
    void rejectsUnauthorizedAndInvalidReads() throws Exception {
        mvc.perform(get("/api/points/me")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/points/history")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/points/me").header("Authorization", "Bearer invalid"))
                .andExpect(status().isUnauthorized());
        long owner = createUser("pagination@example.test");
        invalidPage(owner, "page", "-1");
        invalidPage(owner, "page", "1.5");
        invalidPage(owner, "size", "0");
        invalidPage(owner, "size", "51");
        invalidPage(owner, "size", "abc");
    }

    @Nested
    @DisplayName("UIR-BET-01")
    @TestPropertySource(properties = "real.bet.enabled=true")
    class BetCounters {
        @MockitoBean(name = "realClock")
        Clock realClock;

        @Test
        @DisplayName("reports bets placed today and the bet cap")
        void reportsBetCounters() throws Exception {
            when(realClock.instant()).thenReturn(MIDNIGHT.minusSeconds(1));
            long user = createUser("bet-counter@example.test");
            insertGrant(user, 100, "CHALLENGE", "fund-counter", MIDNIGHT.minusSeconds(10));
            var room = createRoom(user);
            mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.today.betsPlaced").value(0))
                    .andExpect(jsonPath("$.data.today.betCap").value(5));

            var place = post(ROOMS + "/" + room.get("roomId").asLong() + "/bet");
            mvc.perform(as(place, user).contentType("application/json")
                            .content("{\"target\":\"SEAT\",\"stake\":10}"))
                    .andExpect(status().isCreated());
            mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.today.betsPlaced").value(1))
                    .andExpect(jsonPath("$.data.balance").value(90));
            time(MIDNIGHT);
            mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.today.betsPlaced").value(0))
                    .andExpect(jsonPath("$.data.today.betCap").value(5));
        }
    }

    @Nested
    @DisplayName("UIR-BET-04")
    @TestPropertySource(properties = "real.bet.enabled=true")
    class MonthlyBoard {
        @Test
        @DisplayName("rejects a monthly board limit outside 1 to 50")
        void rejectsInvalidMonthlyBoardLimit() throws Exception {
            long user = createUser("monthly-board@example.test");
            String path = "/api/points/bets/monthly";
            for (String limit : List.of("1", "50")) {
                mvc.perform(as(get(path).param("limit", limit), user)).andExpect(status().isOk());
            }
            for (String limit : List.of("51", "0", "-1", "9223372036854775808", "1.5", "")) {
                mvc.perform(as(get(path).param("limit", limit), user)).andExpect(status().isBadRequest());
            }
        }
    }

    private void invalidPage(long user, String name, String value) throws Exception {
        mvc.perform(as(get("/api/points/history").param(name, value), user)).andExpect(status().isBadRequest());
    }
}
