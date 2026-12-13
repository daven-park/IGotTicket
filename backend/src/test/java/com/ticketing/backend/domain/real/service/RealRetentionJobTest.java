package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.real.PublicRoundTestSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@DisplayName("UIR-REAL-09")
@TestPropertySource(properties = "real.retention.cron=-")
class RealRetentionJobTest extends PublicRoundTestSupport {

    private static final Instant OLD = Instant.parse("2026-01-01T00:00:00Z");

    @Autowired ApplicationContext context;
    @Autowired StringRedisTemplate redis;
    @MockitoSpyBean RealRetentionQueueCleanup queues;

    private long owner;

    @BeforeEach
    void prepare() {
        owner = createUser("retention@example.test");
        db.update("UPDATE shedlock SET lock_until = TIMESTAMP '2000-01-01' WHERE name = 'real-retention'");
    }

    @Test
    @DisplayName("deletes concert, seats and bookings of rooms closed more than seven days ago")
    void deletesExpiredRoomInventory() throws Exception {
        var personal = createRoom(owner);
        recordBooking(personal, owner);
        close(personal.get("roomId").asLong(), OLD);
        var round = publicRound(owner, OLD.plusSeconds(60));
        recordBooking(round, owner);
        close(round.get("roomId").asLong(), OLD.plusSeconds(1800));
        var concerts = List.of(personal.get("concertId").asLong(), round.get("concertId").asLong());

        runRetention();

        for (long concert : concerts) {
            assertThat(concertExists(concert)).isFalse();
            assertThat(db.queryForObject("SELECT count(*) FROM seats WHERE concert_id = ?", Integer.class, concert))
                    .isZero();
            assertThat(db.queryForObject("SELECT count(*) FROM bookings WHERE concert_id = ?", Integer.class, concert))
                    .isZero();
        }
    }

    @Test
    @DisplayName("keeps rooms, results and round rankings")
    void preservesResultsAndRankings() throws Exception {
        Instant opens = OLD.plusSeconds(60);
        var round = publicRound(owner, opens);
        long roomId = round.get("roomId").asLong();
        long concertId = round.get("concertId").asLong();
        long other = createUser("other-retention@example.test");
        for (long user : List.of(owner, other)) {
            participant(roomId, user);
        }
        secure(roomId, owner, concertId, opens, 15, 1250);
        open(roomId, 2);
        close(roomId, OLD.plusSeconds(1800));

        runRetention();

        assertThat(concertExists(concertId)).isFalse();
        assertThat(db.queryForObject("SELECT count(*) FROM real_rooms WHERE id = ?", Integer.class, roomId)).isOne();
        assertThat(db.queryForObject("SELECT count(*) FROM real_room_entries WHERE room_id = ?", Integer.class, roomId))
                .isEqualTo(2);
        mvc.perform(as(get(ROOMS + "/" + roomId + "/result"), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                .andExpect(jsonPath("$.data.mode").value("PUBLIC"))
                .andExpect(jsonPath("$.data.totalMs").value(1250))
                .andExpect(jsonPath("$.data.seat.grade").value("VIP"));
        for (String roundId : List.of(Long.toString(roomId), "last")) {
            mvc.perform(as(get(ROUNDS + "/" + roundId + "/ranking"), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.securedCount").value(1))
                    .andExpect(jsonPath("$.data.realCount").value(2))
                    .andExpect(jsonPath("$.data.items[0].totalMs").value(1250))
                    .andExpect(jsonPath("$.data.items[0].clickMs").value(15))
                    .andExpect(jsonPath("$.data.me.rank").value(1));
        }
    }

    @Test
    @DisplayName("skips rooms closed within seven days and active rooms")
    void skipsRecentAndActiveRooms() throws Exception {
        var expired = createRoom(owner);
        close(expired.get("roomId").asLong(), OLD);
        var recent = createRoom(owner);
        close(recent.get("roomId").asLong(), Instant.now().minus(6, ChronoUnit.DAYS));
        var waiting = createRoom(owner);
        var open = publicRound(createUser("open-retention@example.test"), Instant.now().minusSeconds(10));
        open(open.get("roomId").asLong(), 1);

        runRetention();

        assertThat(concertExists(expired.get("concertId").asLong())).isFalse();
        for (var room : List.of(recent, waiting, open)) {
            assertThat(concertExists(room.get("concertId").asLong())).isTrue();
        }
    }

    @Test
    @DisplayName("UIR-REAL-09 leaves inventory and queue keys intact when no room is due for retention")
    void leavesInventoryAndQueueIntactWhenNoRoomIsDue() throws Exception {
        var room = createRoom(owner);
        long concert = room.get("concertId").asLong();
        long seat = recordBooking(room, owner);
        close(room.get("roomId").asLong(), Instant.now().minus(1, ChronoUnit.DAYS));
        redis.opsForValue().set(sequence(concert), "17");

        runRetention();

        assertThat(concertExists(concert)).isTrue();
        assertThat(db.queryForObject("SELECT count(*) FROM bookings WHERE concert_id = ? AND seat_id = ?",
                Integer.class, concert, seat)).isOne();
        assertThat(redis.opsForValue().get(sequence(concert))).isEqualTo("17");
    }

    @Test
    @DisplayName("removes the queue redis keys of the deleted concert")
    void removesOnlyDeletedConcertQueueKeys() throws Exception {
        var room = createRoom(owner);
        close(room.get("roomId").asLong(), OLD);
        long concert = room.get("concertId").asLong();
        long waitingConcert = createRoom(owner).get("concertId").asLong();
        UUID sessionId = UUID.randomUUID();
        String token = "test-admission-token";
        redis.opsForZSet().add(waiting(concert), sessionId.toString(), 1);
        redis.opsForSet().add(active(concert), sessionId.toString());
        redis.opsForZSet().add(waitingExpiration(concert), sessionId.toString(), 1);
        redis.opsForZSet().add(readyExpiration(concert), sessionId.toString(), 1);
        redis.opsForHash().putAll(session(sessionId), Map.of("concertId", Long.toString(concert),
                "userId", Long.toString(owner), "admissionToken", token));
        for (String key : List.of(sequence(concert), admissionRateWindow(concert), userConcertSession(owner, concert),
                token(token), admissionClaim(token), sequence(waitingConcert))) {
            redis.opsForValue().set(key, sessionId.toString());
        }
        redis.opsForValue().set(userConcertSession(owner + 1, concert), UUID.randomUUID().toString());

        runRetention();

        assertThat(redis.hasKey(sequence(waitingConcert))).isTrue();
        for (String key : List.of(waiting(concert), active(concert), waitingExpiration(concert),
                readyExpiration(concert), session(sessionId), sequence(concert), admissionRateWindow(concert),
                userConcertSession(owner, concert), userConcertSession(owner + 1, concert),
                token(token), admissionClaim(token))) {
            assertThat(redis.hasKey(key)).as(key).isFalse();
        }
    }

    @Test
    @DisplayName("UIR-REAL-09 removes a waiting session without an admission token")
    void removesWaitingSessionWithoutAnAdmissionToken() throws Exception {
        var room = createRoom(owner);
        long concert = room.get("concertId").asLong();
        close(room.get("roomId").asLong(), OLD);
        UUID sessionId = UUID.randomUUID();
        String index = userConcertSession(owner, concert);
        redis.opsForZSet().add(waiting(concert), sessionId.toString(), 1);
        redis.opsForHash().put(session(sessionId), "concertId", Long.toString(concert));
        redis.opsForValue().set(index, sessionId.toString());

        runRetention();

        assertThat(concertExists(concert)).isFalse();
        assertThat(redis.hasKey(waiting(concert))).isFalse();
        assertThat(redis.hasKey(session(sessionId))).isFalse();
        assertThat(redis.hasKey(index)).isFalse();
    }

    @Test
    @DisplayName("UIR-REAL-09 finishes queue cleanup when a user index expires after scan")
    void finishesQueueCleanupWhenUserIndexExpiresAfterScan() {
        long concert = 101L;
        UUID sessionId = UUID.randomUUID();
        String index = userConcertSession(owner, concert);
        redis.opsForValue().set(index, sessionId.toString());
        redis.opsForValue().set(sequence(concert), "17");
        redis.opsForZSet().add(waiting(concert), sessionId.toString(), 1);
        redis.opsForHash().put(session(sessionId), "concertId", Long.toString(concert));

        StringRedisTemplate spyTemplate = spy(redis);
        ValueOperations<String, String> values = spy(redis.opsForValue());
        doReturn(values).when(spyTemplate).opsForValue();
        doAnswer(invocation -> {
            redis.delete(index);
            return redis.opsForValue().get(index);
        }).when(values).get(index);

        new RealRetentionQueueCleanup(spyTemplate).deleteConcertKeys(concert);

        verify(values).get(index);
        assertThat(redis.hasKey(index)).isFalse();
        assertThat(redis.hasKey(sequence(concert))).isFalse();
        assertThat(redis.hasKey(waiting(concert))).isFalse();
        assertThat(redis.hasKey(session(sessionId))).isFalse();
    }

    @Test
    @DisplayName("drains every due room in batches within one run")
    void drainsEveryDueRoomInOneRun() throws Exception {
        long newestConcert = createDueRoomsAcrossTwoBatches();

        runRetention();

        assertThat(db.queryForObject("SELECT count(*) FROM concerts WHERE kind = 'REAL'", Integer.class)).isZero();
        assertThat(concertExists(newestConcert)).isFalse();
        assertThat(db.queryForObject("SELECT count(*) FROM real_rooms", Integer.class)).isEqualTo(51);
    }

    @Test
    @DisplayName("commits the first retention batch when the second batch fails")
    void commitsTheFirstBatchWhenTheSecondBatchFails() throws Exception {
        long newestConcert = createDueRoomsAcrossTwoBatches();
        var failure = new IllegalStateException("Queue cleanup failed");
        doThrow(failure).when(queues).deleteConcertKeys(newestConcert);

        assertThatThrownBy(this::runRetention).isSameAs(failure);

        assertThat(db.queryForObject("SELECT count(*) FROM concerts WHERE kind = 'REAL'", Integer.class)).isOne();
        assertThat(concertExists(newestConcert)).isTrue();
        assertThat(db.queryForObject("SELECT count(*) FROM real_rooms", Integer.class)).isEqualTo(51);
    }

    private long createDueRoomsAcrossTwoBatches() throws Exception {
        var room = createRoom(owner);
        long roomId = room.get("roomId").asLong();
        close(roomId, OLD);
        long newestConcert = room.get("concertId").asLong();
        db.update("""
                WITH copied AS (
                    INSERT INTO concerts (title, artist, venue, concert_date, total_seats, available_seats,
                                          price, status, kind, created_at, updated_at)
                    SELECT title, artist, venue, concert_date, total_seats, available_seats,
                           price, status, kind, created_at, updated_at
                    FROM concerts CROSS JOIN generate_series(1, 50) WHERE id = ?
                    RETURNING id
                )
                INSERT INTO real_rooms (user_id, concert_id, template_id, seat_count, bot_count, wait_minutes,
                        seed, target_round, target_zone, fallback_zone, open_at, expires_at, created_at, status, closed_at)
                SELECT user_id, copied.id, template_id, seat_count, bot_count, wait_minutes, seed, target_round,
                       target_zone, fallback_zone, open_at, expires_at, created_at, status, closed_at - interval '1 day'
                FROM real_rooms CROSS JOIN copied WHERE real_rooms.id = ?
                """, newestConcert, roomId);

        return newestConcert;
    }

    private void close(long roomId, Instant closedAt) {
        db.update("UPDATE real_rooms SET status = 'CLOSED', closed_at = ? WHERE id = ?",
                closedAt.atOffset(ZoneOffset.UTC), roomId);
    }

    private boolean concertExists(long concertId) {
        return Boolean.TRUE.equals(db.queryForObject(
                "SELECT EXISTS (SELECT 1 FROM concerts WHERE id = ?)", Boolean.class, concertId));
    }

    private void runRetention() {
        context.getBean("realRetentionJob", Runnable.class).run();
    }
}
