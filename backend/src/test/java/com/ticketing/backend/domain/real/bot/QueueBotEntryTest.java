package com.ticketing.backend.domain.real.bot;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@DisplayName("UIR-REAL-04")
class QueueBotEntryTest extends RealModeTestSupport {

    @Autowired QueueService queue;
    @Autowired StringRedisTemplate redis;

    @Test
    @DisplayName("UIR-REAL-04 internal queue entry reuses the REAL session without writing the owner's click")
    void enterBot_reusesRealSessionAndSkipsOwnerClick() throws Exception {
        long owner = createUser("queue-bot-owner@example.test");
        var created = createRoom(owner);
        long concert = created.get("concertId").asLong();

        var first = queue.enterBot(-1L, concert);
        var second = queue.enterBot(-1L, concert);

        assertThat(first.status()).isEqualTo(QueueSessionStatus.WAITING);
        assertThat(first.position()).isEqualTo(1);
        assertThat(first.reused()).isFalse();
        assertThat(second.uuid()).isEqualTo(first.uuid());
        assertThat(second.reused()).isTrue();
        assertThat(redis.opsForHash().get(QueueRedisKeys.session(first.uuid()), "kind")).isEqualTo("REAL");
        assertThat(redis.opsForZSet().size(QueueRedisKeys.waiting(concert))).isEqualTo(1);
        assertThat(db.queryForObject("SELECT count(*) FROM real_room_entries WHERE room_id = ?",
                Long.class, created.get("roomId").asLong())).isZero();
    }
}
