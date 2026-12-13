package com.ticketing.backend.domain.real.controller;

import com.ticketing.backend.domain.real.RealBetTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.TestPropertySource;


import java.time.temporal.ChronoUnit;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-BET-01, UIR-BET-03")
class RealBetControllerTest extends RealBetTestSupport {

    @Nested
    @DisplayName("UIR-REAL-09")
    class RetainedBet {

        @Autowired ApplicationContext context;

        @Test
        @DisplayName("returns my bet after the room concert was cleaned up")
        void returnsMyBetAfterRetention() throws Exception {
            long player = funded("owner", 1000);
            long outsider = funded("outsider", 1000);
            var round = round(player, OPEN);
            var rooms = List.of(createRoom(player), round);
            for (var room : rooms) {
                place(room, player, "SEAT", 50).andExpect(status().isCreated());
                queue(room, player, 1, 1001);
                finish(room, player);
                db.update("UPDATE real_rooms SET status = 'CLOSED', closed_at = ? WHERE id = ?", utc(OPEN), id(room));
                time(MIDNIGHT.minusSeconds(1));
            }
            time(OPEN.plus(8, ChronoUnit.DAYS));
            db.update("UPDATE shedlock SET lock_until = TIMESTAMP '2000-01-01' WHERE name = 'real-retention'");

            context.getBean("realRetentionJob", Runnable.class).run();

            for (var room : rooms) {
                assertThat(db.queryForObject("SELECT count(*) FROM concerts WHERE id = ?", Integer.class,
                        concert(room))).isZero();
            }
            for (var room : rooms) {
                myBet(room, outsider).andExpect(status().isNotFound());
                myBet(room, player).andExpect(status().isOk())
                        .andExpect(jsonPath("$.data.roomId").value(id(room)))
                        .andExpect(jsonPath("$.data.status").value("WON"));
                place(room, player, "SEAT", 50).andExpect(status().isNotFound());
            }
        }
    }

    @Nested
    @TestPropertySource(properties = "real.public.enabled=true", inheritProperties = false)
    class Disabled {
        @Test
        @DisplayName("UIR-BET-01 returns 404 from all bet endpoints by default")
        void gatesBeforeAuthentication() throws Exception {
            for (var request : List.of(post(ROOMS + "/1/bet"), get(ROOMS + "/1/bet"), get(MONTHLY))) {
                mvc.perform(request).andExpect(status().isNotFound());
                mvc.perform(request.header("Authorization", "Bearer invalid")).andExpect(status().isNotFound());
            }
        }
    }

    @Test
    @DisplayName("UIR-BET-01 creates and reads my bet in personal and joined public rooms")
    void createsAndReads() throws Exception {
        long user = funded("owner", 1000);
        var publicRoom = round(user, OPEN);
        var personal = createRoom(user);
        mvc.perform(get(betPath(personal))).andExpect(status().isUnauthorized());
        for (var room : List.of(personal, publicRoom)) {
            place(room, user, "SEAT", 51).andExpect(status().isCreated())
                    .andExpect(jsonPath("$.data.id").isNumber())
                    .andExpect(jsonPath("$.data.roomId").value(id(room)))
                    .andExpect(jsonPath("$.data.stake").value(51))
                    .andExpect(jsonPath("$.data.multiplier").value(1.5))
                    .andExpect(jsonPath("$.data.status").value("PLACED"))
                    .andExpect(jsonPath("$.data.createdAt").value(MIDNIGHT.minusSeconds(1).toString()))
                    .andExpect(jsonPath("$.data.settledAt").value(nullValue()));
            myBet(room, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.target").value("SEAT"));
        }
        assertThat(amounts(user)).containsExactly(1000, -51, -51);
    }

    @Test
    @DisplayName("UIR-BET-01 returns 204 without a bet and 404 without room access")
    void checksAccess() throws Exception {
        long owner = funded("owner", 1000);
        long other = funded("other", 1000);
        var round = round(owner, OPEN);
        var personal = createRoom(owner);
        for (var room : List.of(round, personal)) {
            myBet(room, owner).andExpect(status().isNoContent()).andExpect(content().string(""));
            myBet(room, other).andExpect(status().isNotFound());
            place(room, other, "SEAT", 10).andExpect(status().isNotFound());
        }
        mvc.perform(as(get(ROOMS + "/999999/bet"), owner)).andExpect(status().isNotFound());
        db.update("UPDATE users SET role = 'BOT' WHERE id = ?", owner);
        mvc.perform(authenticatedAs(get(betPath(personal)), owner, "BOT")).andExpect(status().isNotFound());
        mvc.perform(authenticatedAs(post(betPath(personal)), owner, "BOT").contentType("application/json")
                .content("{\"target\":\"SEAT\",\"stake\":10}")).andExpect(status().isNotFound());
    }

    @Test
    @DisplayName("UIR-BET-01 rejects invalid targets and stakes with 400")
    void validatesPayloadAndBalance() throws Exception {
        long user = funded("owner", 254);
        var room = createRoom(user);
        for (String body : List.of("""
                {"target":"UNKNOWN","stake":10}
                """, """
                {"target":"SEAT","stake":10.0}
                """, """
                {"target":"SEAT","stake":"10"}
                """, """
                {"target":"SEAT","stake":9}
                """, """
                {"target":"SEAT","stake":51}
                """, """
                {"target":"SEAT"}
                """, """
                {"target":"SEAT","stake":2147483648}
                """, """
                {"target":1,"stake":10}
                """, "{}", "{")) {
            placeJson(room, user, body).andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.code").value("REAL_BET_INVALID"));
        }
        place(room, user, "SEAT", 50).andExpect(status().isCreated());

        long wealthyUser = funded("wealthy", 3000);
        var wealthyRoom = createRoom(wealthyUser);
        place(wealthyRoom, wealthyUser, "TOP10", 501).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("REAL_BET_INVALID"));
        place(wealthyRoom, wealthyUser, "TOP10", 500).andExpect(status().isCreated());
    }

    @Test
    @DisplayName("UIR-BET-01 returns 409 at open and for a duplicate bet")
    void refusesOpenAndDuplicate() throws Exception {
        long user = funded("owner", 1000);
        var round = round(user, OPEN);
        var personal = createRoom(user);
        place(personal, user, "TOP10", 10).andExpect(status().isCreated());
        place(personal, user, "TOP10", 10).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("REAL_BET_DUPLICATE"));
        db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id = ?", id(personal));
        place(personal, user, "TOP10", 10).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("REAL_BET_CLOSED"));
        time(OPEN);
        place(round, user, "SEAT", 10).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("REAL_BET_CLOSED"));
        myBet(personal, user).andExpect(status().isOk());
    }

    @Test
    @DisplayName("UIR-BET-01 returns 429 on the sixth bet and resets the limit at KST midnight")
    void resetsCapAtMidnight() throws Exception {
        long user = funded("owner", 90);
        for (int i = 0; i < 5; i++) {
            place(round(user, OPEN.plusSeconds(i)), user, "SEAT", 10).andExpect(status().isCreated());
        }
        var sixth = round(user, OPEN.plusSeconds(5));
        place(sixth, user, "SEAT", 10).andExpect(status().isTooManyRequests())
                .andExpect(jsonPath("$.code").value("REAL_BET_DAILY_LIMIT"));
        insertGrant(user, 10, "CHALLENGE", "next-day-funds", MIDNIGHT);
        time(MIDNIGHT);
        place(sixth, user, "SEAT", 10).andExpect(status().isCreated());
    }

    @Test
    @DisplayName("UIR-BET-03 returns 400 for a personal room below the required difficulty")
    void enforcesDifficulty() throws Exception {
        long user = funded("owner", 1000);
        var room = createRoom(user, VALID_REQUEST.replace("\"seatCount\":300", "\"seatCount\":1000"));
        place(room, user, "SEAT", 10).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("REAL_BET_DIFFICULTY_LOCKED"));
    }
}
