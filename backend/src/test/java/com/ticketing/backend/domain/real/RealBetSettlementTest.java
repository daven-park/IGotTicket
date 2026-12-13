package com.ticketing.backend.domain.real;

import com.fasterxml.jackson.databind.JsonNode;
import com.ticketing.backend.domain.real.service.RealRoomScheduler;
import com.ticketing.backend.domain.real.service.RealRoundLifecycle;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-BET-02")
class RealBetSettlementTest extends RealBetTestSupport {

    @Autowired RealRoomScheduler scheduler;
    @Autowired RealRoundLifecycle publicLifecycle;

    @Test
    @DisplayName("settles open bets on every room and round close path")
    void settlesOnEveryClosePath() throws Exception {
        long user = funded("owner", 1000);
        long winner = funded("winner", 1000);
        long soldOutUser = funded("sold-out", 1000);
        long creator = funded("expiry-cleanup", 1000);
        var wonRoom = createRoom(winner);
        var soldOut = createRoom(soldOutUser);
        var replaced = createRoom(creator);
        place(wonRoom, winner, "SEAT", 10).andExpect(status().isCreated());
        place(soldOut, soldOutUser, "SEAT", 10).andExpect(status().isCreated());
        place(replaced, creator, "SEAT", 10).andExpect(status().isCreated());

        var round = round(user, OPEN);
        var personal = createRoom(user);
        place(round, user, "SEAT", 10).andExpect(status().isCreated());
        place(personal, user, "SEAT", 10).andExpect(status().isCreated());
        queue(wonRoom, winner, 1, 1001);
        finish(wonRoom, winner);
        assertSettled(wonRoom, winner, "WON");

        db.update("UPDATE concerts SET available_seats = 0 WHERE id = ?", concert(soldOut));
        assertThat(state.closeIfSoldOut(concert(soldOut), soldOutUser)).isTrue();
        assertSettled(soldOut, soldOutUser, "LOST");

        var later = OPEN.plusSeconds(7200);
        time(later);
        createRoom(creator);
        assertSettled(replaced, creator, "LOST");

        scheduler.refreshStatuses();
        publicLifecycle.refresh(later, later);
        assertSettled(personal, user, "LOST");
        assertSettled(round, user, "LOST");
        assertThat(amounts(user)).containsExactly(1000, -10, -10, 10);
    }

    private void assertSettled(JsonNode room, long user, String expectedStatus) throws Exception {
        myBet(room, user).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value(expectedStatus))
                .andExpect(jsonPath("$.data.settledAt").isString());
        assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, id(room)))
                .isEqualTo("CLOSED");
    }
}
