package com.ticketing.backend.domain.queue.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.domain.real.entity.RealRoomEntry;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class RealQueueEntryTest extends RealModeTestSupport {

    @Autowired StringRedisTemplate redis;
    @Autowired ObjectMapper json;
    @Autowired QueueAdmissionScheduler scheduler;
    @Autowired RealRoomEntryRepository entries;

    private long owner;
    private long room;
    private long concert;
    private Instant openAt;

    @BeforeEach
    void createRealConcert() throws Exception {
        owner = createUser("queue-owner@example.test");
        var created = createRoom(owner);
        room = created.get("roomId").asLong();
        concert = created.get("concertId").asLong();
        openAt = Instant.now().truncatedTo(ChronoUnit.MILLIS).minusSeconds(5);
        setRoomTimes(room, openAt, openAt.plusSeconds(1800));
    }

    @Test
    @DisplayName("UIR-REAL-03 오픈 전에는 409 TICKET_NOT_OPEN이고 세션과 결과를 쓰지 않는다")
    void enter_beforeOpen_doesNotWrite() throws Exception {
        moveOpeningToFuture();

        enter(owner).andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("TICKET_NOT_OPEN"));
        assertNothingRecorded();
    }

    @Test
    @DisplayName("UIR-REAL-03 오픈 시각부터 최초 서버 수신 시각 차이를 클릭 ms로 저장한다")
    void enter_afterOpen_recordsServerClickAndPosition() throws Exception {
        redis.opsForZSet().add(QueueRedisKeys.waiting(concert), "earlier", -1);
        Instant before = Instant.now();

        enter(owner).andExpect(status().isCreated()).andExpect(jsonPath("$.data.position").value(2));

        RealRoomEntry entry = entry();
        assertThat(entry.getClickMs()).isBetween(
                ChronoUnit.MILLIS.between(openAt, before), ChronoUnit.MILLIS.between(openAt, Instant.now()));
        assertThat(entry.getQueuePosition()).isEqualTo(2);
        assertThat(entry.getQueueTotal()).isEqualTo(2);
    }

    @Test
    @DisplayName("UIR-REAL-03 중복 진입은 최초 클릭 ms와 순번을 보존한다")
    void enter_twice_preservesFirstClick() throws Exception {
        String uuid = enteredUuid();
        RealRoomEntry first = entry();

        redis.opsForZSet().add(QueueRedisKeys.waiting(concert), "earlier", -1);
        enter(owner).andExpect(status().isOk()).andExpect(jsonPath("$.data.uuid").value(uuid))
                .andExpect(jsonPath("$.data.position").value(2));
        assertFirstEntry(first);
    }

    @Test
    @DisplayName("UIR-REAL-03 실전 진입과 교체는 방 소유자만 할 수 있다")
    void enterAndReplace_otherUser_returnNotFound() throws Exception {
        long other = createUser("queue-other@example.test");

        enter(other).andExpect(status().isNotFound());
        assertNothingRecorded();

        String uuid = enteredUuid();
        replace(other, uuid).andExpect(status().isNotFound());
        assertThat(redis.opsForZSet().score(QueueRedisKeys.waiting(concert), uuid)).isNotNull();
    }

    @Test
    @DisplayName("UIR-REAL-03 오픈 전 교체는 409 TICKET_NOT_OPEN이고 대기열과 결과를 변경하지 않는다")
    void replace_beforeOpen_doesNotWrite() throws Exception {
        moveOpeningToFuture();

        replace(owner, UUID.randomUUID().toString()).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("TICKET_NOT_OPEN"));
        assertNothingRecorded();
    }

    @Test
    @DisplayName("UIR-REAL-03 닫히거나 만료된 방의 진입과 교체는 410 REAL_ROOM_CLOSED를 반환한다")
    void enterAndReplace_expiredOrClosed_returnGone() throws Exception {
        setRoomTimes(room, openAt.minusSeconds(1800), openAt);
        assertClosedRequests();

        setRoomTimes(room, openAt, openAt.plusSeconds(1800));
        db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id = ?", room);
        assertClosedRequests();
        assertNothingRecorded();
    }

    @Test
    @DisplayName("UIR-REAL-03 세션 교체는 최초 클릭 ms와 순번을 보존한다")
    void replace_afterEnter_preservesFirstClick() throws Exception {
        String uuid = enteredUuid();
        RealRoomEntry first = entry();
        redis.opsForZSet().add(QueueRedisKeys.waiting(concert), "earlier", -1);

        replace(owner, uuid).andExpect(status().isCreated()).andExpect(jsonPath("$.data.position").value(2));
        assertFirstEntry(first);
    }

    @Test
    @DisplayName("UIR-REAL-05 실전 대기열의 예상 시간에 실전 입장 속도를 적용한다")
    void enterAndStatus_realConcert_useRealRate() throws Exception {
        enqueueEarlierUsers();

        String body = enter(owner).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.estimatedWaitSeconds").value(2))
                .andReturn().getResponse().getContentAsString();
        String uuid = json.readTree(body).at("/data/uuid").asText();
        mvc.perform(as(get("/api/queue/status/{uuid}/snapshot", uuid), owner))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.estimatedWaitSeconds").value(2));
    }

    @Test
    @DisplayName("UIR-REAL-13 saves the first queue estimate in the result")
    void enter_storesFirstQueueEstimate() throws Exception {
        String uuid = enteredUuid();
        enqueueEarlierUsers();
        enter(owner).andExpect(status().isOk()).andExpect(jsonPath("$.data.estimatedWaitSeconds").value(2));
        replace(owner, uuid).andExpect(status().isCreated());

        result().andExpect(jsonPath("$.data.queuePosition").value(1))
                .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(1));
    }

    @Test
    @DisplayName("UIR-REAL-13 recovers the first estimate after the queue advances")
    void enter_waitingWithMissingEntry_recoversFirstEstimate() throws Exception {
        enqueueEarlierUsers();
        String uuid = enteredUuid();
        entries.deleteById(entry().getId());
        redis.opsForZSet().removeRange(QueueRedisKeys.waiting(concert), 0, 199);

        enter(owner).andExpect(status().isOk()).andExpect(jsonPath("$.data.uuid").value(uuid))
                .andExpect(jsonPath("$.data.position").value(1))
                .andExpect(jsonPath("$.data.estimatedWaitSeconds").value(1));
        result().andExpect(jsonPath("$.data.queuePosition").value(201))
                .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(2));
    }

    @Test
    @DisplayName("UIR-REAL-13 keeps the estimate unknown when the first queue position is missing")
    void enter_oldWaitingSession_doesNotInventEstimate() throws Exception {
        String uuid = enteredUuid();
        entries.deleteById(entry().getId());
        redis.opsForHash().delete(QueueRedisKeys.session(UUID.fromString(uuid)), "entryPosition");

        enter(owner).andExpect(status().isOk());
        result().andExpect(jsonPath("$.data.queuePosition").value(1))
                .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(nullValue()));
    }

    private ResultActions result() throws Exception {
        return mvc.perform(as(get("/api/real/rooms/{room}/result", room), owner)).andExpect(status().isOk());
    }

    private void enqueueEarlierUsers() {
        for (int i = 0; i < 200; i++) {
            redis.opsForZSet().add(QueueRedisKeys.waiting(concert), "earlier-" + i, -1);
        }
    }

    @Test
    @DisplayName("READY re-entry restores a missing entry using the original queue position and total")
    void enter_readySessionWithMissingEntry_recoversQueueCounts() throws Exception {
        String uuid = enteredUuid();
        RealRoomEntry first = entry();
        entries.deleteById(first.getId());
        scheduler.processQueues();

        enter(owner).andExpect(status().isOk()).andExpect(jsonPath("$.data.uuid").value(uuid))
                .andExpect(jsonPath("$.data.status").value("READY"));

        assertThat(entry().getQueuePosition()).isEqualTo(first.getQueuePosition());
        assertThat(entry().getQueueTotal()).isEqualTo(first.getQueueTotal());
        result().andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(1));
    }

    @Test
    @DisplayName("READY re-entry preserves the stored entry when Redis entry metadata is incomplete")
    void enter_readySessionWithPartialRedisMetadata_preservesResult() throws Exception {
        String uuid = enteredUuid();
        RealRoomEntry first = entry();
        scheduler.processQueues();
        String session = QueueRedisKeys.session(UUID.fromString(uuid));
        redis.opsForHash().delete(session, "entryTotal");

        enter(owner).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("READY"));
        assertFirstEntry(first);

        redis.opsForHash().delete(session, "entryPosition");
        enter(owner).andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("READY"));
        assertFirstEntry(first);
    }

    private void assertClosedRequests() throws Exception {
        enter(owner).andExpect(status().isGone()).andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));
        replace(owner, UUID.randomUUID().toString()).andExpect(status().isGone())
                .andExpect(jsonPath("$.code").value("REAL_ROOM_CLOSED"));
    }

    private void moveOpeningToFuture() {
        setRoomTimes(room, openAt.plusSeconds(90), openAt.plusSeconds(1890));
    }

    private void assertNothingRecorded() {
        assertThat(redis.keys("queue:*")).isEmpty();
        assertThat(entries.findById(new RealRoomEntryId(room, owner))).isEmpty();
    }

    private RealRoomEntry entry() {
        return entries.findById(new RealRoomEntryId(room, owner)).orElseThrow();
    }

    private void assertFirstEntry(RealRoomEntry first) {
        assertThat(entry()).usingRecursiveComparison().isEqualTo(first);
    }

    private String enteredUuid() throws Exception {
        String body = enter(owner).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return json.readTree(body).at("/data/uuid").asText();
    }

    private ResultActions enter(long user) throws Exception {
        return perform(post("/api/queue/enter"), user,
                """
                {"concertId":%d,"clientId":"first-tab"}
                """.formatted(concert));
    }

    private ResultActions replace(long user, String uuid) throws Exception {
        return perform(post("/api/queue/replace"), user,
                """
                {"concertId":%d,"uuid":"%s","clientId":"second-tab"}
                """.formatted(concert, uuid));
    }

    private ResultActions perform(MockHttpServletRequestBuilder request, long user, String body) throws Exception {
        return mvc.perform(as(request, user).contentType("application/json").content(body));
    }
}
