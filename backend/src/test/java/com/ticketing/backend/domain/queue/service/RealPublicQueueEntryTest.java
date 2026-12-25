package com.ticketing.backend.domain.queue.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.real.PublicRoundTestSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.web.servlet.ResultActions;

import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@DisplayName("UIR-ROUND-03")
class RealPublicQueueEntryTest extends PublicRoundTestSupport {

    @Autowired StringRedisTemplate redis;
    @Autowired ObjectMapper json;

    private long user;
    private long round;
    private long concert;

    @BeforeEach
    void setupRound() throws Exception {
        user = createUser("queue-public@example.test");
        var created = publicRound(user, Instant.now().plusSeconds(60));
        round = created.get("roomId").asLong();
        concert = created.get("concertId").asLong();
    }

    @Test
    @DisplayName("UIR-ROUND-03 requires membership for public queue entry and replacement")
    void membership() throws Exception {
        enter().andExpect(status().isNotFound());
        replace(UUID.randomUUID().toString()).andExpect(status().isNotFound());
        assertThat(redis.opsForZSet().size(QueueRedisKeys.waiting(concert))).isZero();
    }

    @Test
    @DisplayName("UIR-ROUND-03 rejects a joined user before open or after closure without recording an entry")
    void timeWindow() throws Exception {
        participant(round, user);
        enter().andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("TICKET_NOT_OPEN"));
        replace(UUID.randomUUID().toString()).andExpect(status().isConflict());
        db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id = ?", round);
        enter().andExpect(status().isGone()).andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));
        replace(UUID.randomUUID().toString()).andExpect(status().isGone());
        assertThat(db.queryForMap("SELECT click_ms, queue_position, queue_total FROM real_room_entries")
                .values()).containsOnlyNulls();
        assertThat(redis.opsForZSet().size(QueueRedisKeys.waiting(concert))).isZero();
    }

    @Test
    @DisplayName("UIR-ROUND-03 fills the joined user's first queue record and preserves it on retry")
    void firstClick() throws Exception {
        participant(round, user);
        db.update("UPDATE real_rooms SET open_at = ? WHERE id = ?",
                Instant.now().minusSeconds(5).atOffset(ZoneOffset.UTC), round);
        String response = enter().andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        String uuid = json.readTree(response).at("/data/uuid").asText();
        var first = db.queryForMap("SELECT click_ms, queue_position, queue_total FROM real_room_entries");
        assertThat(first).containsEntry("queue_position", 1).containsEntry("queue_total", 10000);
        assertThat((Long) first.get("click_ms")).isPositive();
        assertThat(db.queryForMap("SELECT status, real_count, bot_count FROM real_rooms WHERE id = ?", round))
                .containsEntry("status", "OPEN").containsEntry("real_count", 1).containsEntry("bot_count", 9999);
        enter().andExpect(status().isOk()).andExpect(jsonPath("$.data.uuid").value(uuid));
        replace(uuid).andExpect(status().isCreated());
        assertThat(db.queryForMap("SELECT click_ms, queue_position, queue_total FROM real_room_entries"))
                .isEqualTo(first);
        mvc.perform(as(get("/api/real/rooms/{room}/result", round), user))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.queuePosition").value(1))
                .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(1));
    }

    private ResultActions enter() throws Exception {
        return mvc.perform(as(post("/api/queue/enter").contentType("application/json")
                .content("""
                        {"concertId":%d,"clientId":"first"}
                        """.formatted(concert)), user));
    }

    private ResultActions replace(String uuid) throws Exception {
        return mvc.perform(as(post("/api/queue/replace").contentType("application/json")
                .content("""
                        {"concertId":%d,"clientId":"replacement","uuid":"%s"}
                        """.formatted(concert, uuid)), user));
    }
}
