package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.real.PublicRoundTestSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.ResultActions;

import java.time.Instant;
import java.time.temporal.ChronoUnit;

import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@DisplayName("UIR-ROUND-04")
class RealRoundRankingTest extends PublicRoundTestSupport {

    private long round;
    private long winner;
    private long slower;
    private long missed;

    @BeforeEach
    void createResults() throws Exception {
        winner = createUser("winner@example.test");
        slower = createUser("slower@example.test");
        missed = createUser("missed@example.test");
        long tied = createUser("tied@example.test");
        long bot = createUser("ranking-bot@example.test");
        db.update("UPDATE users SET role = 'BOT' WHERE id = ?", bot);
        Instant opens = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(10);
        var created = publicRound(winner, opens);
        round = created.get("roomId").asLong();
        long concert = created.get("concertId").asLong();
        for (long user : new long[]{winner, slower, missed, tied}) {
            participant(round, user);
        }
        secure(round, winner, concert, opens, 300, 500);
        secure(round, slower, concert, opens, 100, 1000);
        secure(round, tied, concert, opens, 200, 1000);
        db.update("""
                INSERT INTO bookings (user_id, concert_id, seat_id, status, total_price, booked_at)
                SELECT ?, ?, min(id), 'CONFIRMED', 165000, now() FROM seats WHERE concert_id = ?
                """, bot, concert, concert);
        open(round, 4);
    }

    @Test
    @DisplayName("UIR-ROUND-04 ranks only real users with seats by total time then click time")
    void ordering() throws Exception {
        ranking(winner, 10).andExpect(jsonPath("$.data.items[*].rank").value(contains(1, 2, 3)))
                .andExpect(jsonPath("$.data.items[*].clickMs").value(contains(300, 100, 200)))
                .andExpect(jsonPath("$.data.items[*].totalMs").value(contains(500, 1000, 1000)))
                .andExpect(jsonPath("$.data.me.rank").value(1));
    }

    @Test
    @DisplayName("UIR-ROUND-04 limits the items without limiting the counts or my rank")
    void limit() throws Exception {
        ranking(slower, 1).andExpect(jsonPath("$.data.items.length()").value(1))
                .andExpect(jsonPath("$.data.realCount").value(4))
                .andExpect(jsonPath("$.data.securedCount").value(3))
                .andExpect(jsonPath("$.data.me.rank").value(2));
    }

    @Test
    @DisplayName("UIR-ROUND-04 returns null for my rank when I have no secured seat")
    void unranked() throws Exception {
        ranking(missed, 5).andExpect(jsonPath("$.data.me").value(nullValue()));
    }

    private ResultActions ranking(long user, int limit) throws Exception {
        return mvc.perform(as(get(ROUNDS + "/" + round + "/ranking").param("limit", Integer.toString(limit)), user))
                .andExpect(status().isOk());
    }
}
