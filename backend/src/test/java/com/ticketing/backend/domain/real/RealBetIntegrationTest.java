package com.ticketing.backend.domain.real;

import com.fasterxml.jackson.databind.JsonNode;
import com.ticketing.backend.domain.real.service.RealRoomScheduler;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.test.context.TestPropertySource;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.stream.IntStream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-BET-01, UIR-BET-02, UIR-BET-03")
@TestPropertySource(properties = "real.scheduler-interval=1h")
class RealBetIntegrationTest extends RealBetTestSupport {

    @Autowired RealRoomScheduler scheduler;

    @Test
    @DisplayName("UIR-BET-01 serializes concurrent placements before checking the balance and daily limit")
    void serializesPlacements() throws Exception {
        long lowBalance = funded("low-balance", 50);
        long highBalance = funded("high-balance", 1000);
        var rooms = new ArrayList<JsonNode>();
        for (int i = 0; i < 6; i++) {
            rooms.add(round(lowBalance, OPEN.plusSeconds(i)));
            participant(id(rooms.get(i)), highBalance);
        }
        List<Callable<Integer>> attempts = IntStream.range(0, 6).<Callable<Integer>>mapToObj(i ->
                () -> place(rooms.get(i), highBalance, "SEAT", 10).andReturn().getResponse().getStatus()).toList();
        assertThat(concurrently(attempts)).containsExactlyInAnyOrder(201, 201, 201, 201, 201, 429);
        assertThat(concurrently(List.<Callable<Integer>>of(
                () -> place(rooms.get(0), lowBalance, "SEAT", 10).andReturn().getResponse().getStatus(),
                () -> place(rooms.get(1), lowBalance, "SEAT", 10).andReturn().getResponse().getStatus()
        ))).containsExactlyInAnyOrder(201, 400);
        assertThat(amounts(lowBalance)).containsExactly(50, -10);
        assertThat(amounts(highBalance)).containsExactly(1000, -10, -10, -10, -10, -10);
    }

    @Test
    @DisplayName("UIR-BET-01 rolls back placement and debit together")
    void rollsBackPlacement() throws Exception {
        long user = funded("owner", 1000);
        var room = createRoom(user);
        rejectGrants("BET_STAKE");
        try {
            place(room, user, "SEAT", 11).andExpect(status().isInternalServerError());
            myBet(room, user).andExpect(status().isNoContent());
            assertThat(amounts(user)).containsExactly(1000);
        } finally {
            allowGrants();
        }
        place(room, user, "SEAT", 11).andExpect(status().isCreated());
        assertThat(amounts(user)).containsExactly(1000, -11);
    }

    @ParameterizedTest
    @CsvSource({"SEAT,16", "TOP30,22", "TOP10,33"})
    @DisplayName("UIR-BET-02 applies all fixed multipliers and floors the winning payout")
    void paysFixedMultiplier(String target, int payout) throws Exception {
        long user = funded("owner", 1000);
        var room = createRoom(user);
        place(room, user, target, 11).andExpect(status().isCreated());
        queue(room, user, 1, 1001);
        finish(room, user);
        myBet(room, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("WON"))
                .andExpect(jsonPath("$.data.settledAt").value(OPEN.toString()));
        assertThat(amounts(user)).containsExactly(1000, -11, 174, payout);
    }

    @ParameterizedTest
    @CsvSource({
            "false,TOP10,100,WON", "false,TOP10,101,LOST", "false,TOP30,300,WON", "false,TOP30,301,LOST",
            "true,TOP10,1000,WON", "true,TOP10,1001,LOST", "true,TOP30,3000,WON", "true,TOP30,3001,LOST"
    })
    @DisplayName("UIR-BET-02 uses P7 competitor denominators at both rank thresholds")
    void usesFixedDenominators(boolean publicRoom, String target, int position, String outcome) throws Exception {
        long user = funded("owner", 1000);
        var room = publicRoom ? round(user, OPEN) : createRoom(user);
        place(room, user, target, 11).andExpect(status().isCreated());
        queue(room, user, position, publicRoom ? 11000 : 400);
        finish(room, user);
        myBet(room, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value(outcome));
    }

    @Test
    @DisplayName("UIR-BET-02 settles sold-out and expired bets without a second debit")
    void losesWithoutAnotherDebit() throws Exception {
        long user = funded("owner", 1000);
        var soldOut = createRoom(user);
        place(soldOut, user, "SEAT", 11).andExpect(status().isCreated());
        db.update("UPDATE concerts SET available_seats = 0 WHERE id = ?", concert(soldOut));
        assertThat(state.closeIfSoldOut(concert(soldOut), user)).isTrue();
        assertThat(state.closeIfSoldOut(concert(soldOut), user)).isFalse();
        myBet(soldOut, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("LOST"));

        var expired = createRoom(user);
        place(expired, user, "SEAT", 11).andExpect(status().isCreated());
        time(OPEN.plusSeconds(7200));
        createRoom(user);
        myBet(expired, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("LOST"));
        assertThat(amounts(user)).containsExactly(1000, -11, -11);
    }

    @Test
    @DisplayName("UIR-BET-02 settles only once across result retries and room closure")
    void remainsSettledOnRetry() throws Exception {
        long user = funded("owner", 1000);
        var room = round(user, OPEN);
        place(room, user, "SEAT", 11).andExpect(status().isCreated());
        queue(room, user, 1, 10000);
        finish(room, user);
        finish(room, user);
        db.update("UPDATE concerts SET available_seats = 0 WHERE id = ?", concert(room));
        assertThat(state.closeIfSoldOut(concert(room), user)).isTrue();
        myBet(room, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("WON"));
        assertThat(amounts(user)).containsExactly(1000, -11, 300, 16, 10);
    }

    @Test
    @DisplayName("UIR-BET-02 rolls back the result and settlement when the win write fails")
    void rollsBackWin() throws Exception {
        long user = funded("owner", 1000);
        var room = createRoom(user);
        place(room, user, "SEAT", 11).andExpect(status().isCreated());
        queue(room, user, 1, 1001);
        // Refresh with the room creation clock before finish() advances it to booking time.
        scheduler.refreshStatuses();
        rejectGrants("BET_WIN");
        try {
            assertThatThrownBy(() -> finish(room, user)).isInstanceOf(DataIntegrityViolationException.class);
            assertThat(db.queryForObject("SELECT booked_at IS NULL FROM real_room_entries WHERE room_id = ?",
                    Boolean.class, id(room))).isTrue();
            assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, id(room)))
                    .isEqualTo("WAITING");
            myBet(room, user).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("PLACED"));
            assertThat(amounts(user)).containsExactly(1000, -11);
        } finally {
            allowGrants();
        }
        finish(room, user);
        assertThat(amounts(user)).containsExactly(1000, -11, 174, 16);
    }

    @ParameterizedTest
    @CsvSource({"500,1000,201", "501,1000,400", "500,999,400"})
    @DisplayName("UIR-BET-03 enforces both inclusive personal difficulty boundaries")
    void appliesBothDifficultyBoundaries(int seatCount, int botCount, int expectedStatus) throws Exception {
        long user = funded("owner", 1000);
        var room = createRoom(user);
        if (expectedStatus == 201) {
            db.update("UPDATE real_rooms SET seat_count = ? WHERE id = ?", seatCount, id(room));
            place(room, user, "SEAT", 10).andExpect(status().isCreated());
            return;
        }
        var actual = tx.execute(transaction -> {
            // Current templates exclude the immediately adjacent values. Roll back the fixture and DDL together.
            transaction.setRollbackOnly();
            db.execute("ALTER TABLE real_rooms DROP CONSTRAINT ck_real_rooms_mode_options");
            db.update("UPDATE real_rooms SET seat_count = ?, bot_count = ? WHERE id = ?", seatCount, botCount, id(room));
            try {
                return place(room, user, "SEAT", 10).andReturn().getResponse().getStatus();
            } catch (Exception exception) {
                throw new IllegalStateException(exception);
            }
        });
        assertThat(actual).isEqualTo(expectedStatus);
    }
}
