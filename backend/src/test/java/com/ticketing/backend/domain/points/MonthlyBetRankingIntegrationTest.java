package com.ticketing.backend.domain.points;

import com.ticketing.backend.domain.real.RealBetTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.ResultActions;

import java.time.Instant;
import java.util.List;

import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-BET-04")
class MonthlyBetRankingIntegrationTest extends RealBetTestSupport {

    @Test
    @DisplayName("UIR-BET-04 ranks wins by gross payout and breaks ties by earliest reach")
    void ranksByGrossPayoutAndTime() throws Exception {
        long earlierId = createUser("first@example.test");
        long earlierReach = createUser("second@example.test");
        long sameReach = createUser("third@example.test");
        long bot = createUser("bot@example.test");
        db.update("UPDATE users SET role = 'BOT' WHERE id = ?", bot);
        insertGrant(bot, 999, "BET_WIN", "bot-win", MIDNIGHT);
        insertGrant(earlierId, 90, "BET_WIN", "first-win", MIDNIGHT);
        insertGrant(earlierId, 10, "BET_WIN", "last-win", MIDNIGHT.plusSeconds(5));
        insertGrant(earlierReach, 100, "BET_WIN", "earlier-reach", MIDNIGHT.plusSeconds(1));
        insertGrant(sameReach, 100, "BET_WIN", "same-time", MIDNIGHT.plusSeconds(1));
        insertGrant(earlierReach, -400, "BET_STAKE", "ignored", MIDNIGHT);
        db.update("UPDATE users SET name = 'Earliest' WHERE id = ?", earlierReach);
        db.update("UPDATE users SET name = 'Same' WHERE id = ?", sameReach);

        ranking(earlierId).andExpect(jsonPath("$.data.items.length()").value(3))
                .andExpect(jsonPath("$.data.items[0].nickname").value("Earliest"))
                .andExpect(jsonPath("$.data.items[1].nickname").value("Same"))
                .andExpect(jsonPath("$.data.me.rank").value(3))
                .andExpect(jsonPath("$.data.me.wins").value(2))
                .andExpect(jsonPath("$.data.me.wonPoints").value(100));
    }

    @Test
    @DisplayName("UIR-BET-04 starts a new ranking at the first KST midnight of the month")
    void switchesMonthAtKstMidnight() throws Exception {
        long user = createUser("winner@example.test");
        Instant boundary = Instant.parse("2026-12-31T15:00:00Z");
        insertGrant(user, 150, "BET_WIN", "december", boundary.minusSeconds(1));
        insertGrant(user, 30, "BET_WIN", "january", boundary);
        time(boundary.minusSeconds(1));
        ranking(user).andExpect(jsonPath("$.data.month").value("2026-12"))
                .andExpect(jsonPath("$.data.me.wonPoints").value(150));
        time(boundary);
        ranking(user).andExpect(jsonPath("$.data.month").value("2027-01"))
                .andExpect(jsonPath("$.data.me.wonPoints").value(30));
    }

    @Test
    @DisplayName("UIR-BET-04 returns the monthly JSON with a default limit of five and my rank outside the list")
    void keepsMyRankOutsidePage() throws Exception {
        long me = createUser("me@example.test");
        insertGrant(me, 15, "BET_WIN", "mine", MIDNIGHT);
        for (int i = 0; i < 5; i++) {
            long winner = createUser("winner" + i + "@example.test");
            insertGrant(winner, 90 - i, "BET_WIN", "win-" + i, MIDNIGHT);
        }
        ranking(me).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.message").value(nullValue()))
                .andExpect(jsonPath("$.data.month").value("2026-12"))
                .andExpect(jsonPath("$.data.items.length()").value(5))
                .andExpect(jsonPath("$.data.items[4].rank").value(5))
                .andExpect(jsonPath("$.data.me.rank").value(6));
        mvc.perform(as(get(MONTHLY).param("limit", "1"), me)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items.length()").value(1))
                .andExpect(jsonPath("$.data.me.rank").value(6));
    }

    @Test
    @DisplayName("UIR-BET-04 returns an empty list and null rank without wins and rejects invalid limits")
    void handlesEmptyRankingAndInvalidLimits() throws Exception {
        long user = createUser("unranked@example.test");
        ranking(user).andExpect(jsonPath("$.data.items").isEmpty())
                .andExpect(jsonPath("$.data.me").value(nullValue()));
        for (String invalid : List.of("", "0", "-1", "1.5", "abc")) {
            mvc.perform(as(get(MONTHLY).param("limit", invalid), user)).andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.code").doesNotExist());
        }
    }

    private ResultActions ranking(long user) throws Exception {
        return mvc.perform(as(get(MONTHLY), user)).andExpect(status().isOk());
    }
}
