package com.ticketing.backend.domain.real;

import com.fasterxml.jackson.databind.JsonNode;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.points.PointsTestSupport;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import com.ticketing.backend.domain.real.service.RealRoomStateService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Clock;
import java.time.Instant;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@TestPropertySource(properties = "real.bet.enabled=true")
public abstract class RealBetTestSupport extends PointsTestSupport {

    protected static final Instant OPEN = MIDNIGHT.plusSeconds(60);
    protected static final String MONTHLY = "/api/points/bets/monthly";

    @Autowired RealRoomRepository rooms;
    @Autowired SeatRepository seats;
    @Autowired RealRoomStateService state;
    @Autowired TransactionTemplate tx;

    @MockitoBean(name = "realClock")
    Clock realClock;

    @Override
    protected void time(Instant instant) {
        super.time(instant);
        when(realClock.instant()).thenReturn(instant);
    }

    protected long funded(String name, int balance) {
        long user = createUser(name + "@example.test");
        insertGrant(user, balance, "CHALLENGE", "fund:" + user, MIDNIGHT.minusSeconds(20));
        return user;
    }

    protected JsonNode round(long user, Instant opens) throws Exception {
        var room = publicRound(user, opens);
        participant(id(room), user);
        return room;
    }

    protected static long id(JsonNode room) {
        return room.path("roomId").asLong();
    }

    protected static long concert(JsonNode room) {
        return room.path("concertId").asLong();
    }

    protected static String betPath(JsonNode room) {
        return ROOMS + "/" + id(room) + "/bet";
    }

    protected ResultActions place(JsonNode room, long user, String target, int stake) throws Exception {
        return placeJson(room, user, """
                {"target":"%s","stake":%d}
                """.formatted(target, stake));
    }

    protected ResultActions placeJson(JsonNode room, long user, String json) throws Exception {
        return mvc.perform(as(post(betPath(room)).contentType("application/json").content(json), user));
    }

    protected ResultActions myBet(JsonNode room, long user) throws Exception {
        return mvc.perform(as(get(betPath(room)), user));
    }

    protected void queue(JsonNode room, long user, int position, int queueTotal) {
        db.update("""
                INSERT INTO real_room_entries (room_id, user_id, click_ms, queue_position, queue_total)
                VALUES (?, ?, 100, ?, ?)
                ON CONFLICT (room_id, user_id) DO UPDATE
                SET click_ms = EXCLUDED.click_ms, queue_position = EXCLUDED.queue_position,
                    queue_total = EXCLUDED.queue_total
                """, id(room), user, position, queueTotal);
    }

    protected void finish(JsonNode room, long user) {
        time(OPEN);
        long seatId = db.queryForObject("SELECT min(id) FROM seats WHERE concert_id = ?", Long.class, concert(room));
        tx.executeWithoutResult(status -> {
            var locked = rooms.findOwnedRoomForUpdate(concert(room), user)
                    .or(() -> rooms.lockPublicRound(id(room))).orElseThrow();
            state.finishBooking(locked, user, seats.getReferenceById(seatId), OPEN);
        });
    }
}
