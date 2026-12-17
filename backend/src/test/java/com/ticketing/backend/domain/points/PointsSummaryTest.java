package com.ticketing.backend.domain.points;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class PointsSummaryTest extends PointsTestSupport {

    @Test
    @DisplayName("UIR-MK-27 sums today's game grants in KST excluding pet and spend entries")
    void sumsOnlyGameGrants() throws Exception {
        long user = createUser("player@example.test");
        long other = createUser("other@example.test");
        var today = MIDNIGHT.minusSeconds(1);
        insertGrant(user, 30, "CHALLENGE", "challenge", today);
        insertGrant(user, 60, "REAL_PERSONAL", "personal", today);
        insertGrant(user, 100, "REAL_PUBLIC_SUCCESS", "success", today);
        insertGrant(user, 10, "REAL_PUBLIC_JOIN", "join", today);
        insertGrant(user, 40, "BET_WIN", "win", today);
        insertGrant(user, -20, "BET_STAKE", "stake", today);
        insertGrant(user, 2, "PET_IDLE", "idle", today);
        insertGrant(user, -10, "PET_SPEND", "snack", today);
        insertGrant(other, 50, "CHALLENGE", "other", today);

        mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.today.gameGranted").value(240))
                .andExpect(jsonPath("$.data.today.challengeGranted").value(30))
                .andExpect(jsonPath("$.data.balance").value(212));
    }

    @Test
    @DisplayName("UIR-MK-27 resets at KST midnight")
    void resetsAtMidnight() throws Exception {
        long user = createUser("player@example.test");
        insertGrant(user, 10, "REAL_PUBLIC_JOIN", "before", MIDNIGHT.minusSeconds(1));
        insertGrant(user, 50, "REAL_PERSONAL", "at", MIDNIGHT);
        mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.today.gameGranted").value(10));
        time(MIDNIGHT);
        mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.today.gameGranted").value(50));
        time(MIDNIGHT.plusSeconds(86400));
        mvc.perform(as(get("/api/points/me"), user)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.today.gameGranted").value(0));
    }
}
