package com.ticketing.backend.domain.real.controller;

import com.ticketing.backend.domain.real.RealModeTestSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.TestPropertySource;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class RealRoomControllerTest extends RealModeTestSupport {

    long owner;

    @BeforeEach
    void createOwner() {
        owner = createUser("owner@example.test");
    }

    @Nested
    @DisplayName("UIR-REAL-09")
    @TestPropertySource(properties = "real.retention.cron=-")
    class RetainedResult {

        @Autowired ApplicationContext context;

        @Test
        @DisplayName("returns a result after the room concert was cleaned up")
        void returnsResultAfterRetention() throws Exception {
            var booked = createRoom(owner);
            recordBooking(booked, owner);
            closeForRetention(booked.get("roomId").asLong());

            var soldOut = createRoom(owner);
            db.update("UPDATE concerts SET available_seats = 0 WHERE id = ?", soldOut.get("concertId").asLong());
            closeForRetention(soldOut.get("roomId").asLong());

            var unfinished = createRoom(owner);
            closeForRetention(unfinished.get("roomId").asLong());
            db.update("UPDATE shedlock SET lock_until = TIMESTAMP '2000-01-01' WHERE name = 'real-retention'");

            context.getBean("realRetentionJob", Runnable.class).run();

            for (var room : List.of(booked, soldOut, unfinished)) {
                assertThat(db.queryForObject("SELECT count(*) FROM concerts WHERE id = ?",
                        Integer.class, room.get("concertId").asLong())).isZero();
            }
            mvc.perform(as(get(ROOMS + "/" + booked.get("roomId").asLong() + "/result"), owner))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                    .andExpect(jsonPath("$.data.clickMs").value(214))
                    .andExpect(jsonPath("$.data.queuePosition").value(17))
                    .andExpect(jsonPath("$.data.queueTotal").value(1001))
                    .andExpect(jsonPath("$.data.seat.grade").value("VIP"))
                    .andExpect(jsonPath("$.data.seat.section").value("VIP"))
                    .andExpect(jsonPath("$.data.seat.row").value("1"))
                    .andExpect(jsonPath("$.data.seat.number").value(1))
                    .andExpect(jsonPath("$.data.totalMs").value(1250));
            mvc.perform(as(get(ROOMS + "/" + soldOut.get("roomId").asLong() + "/result"), owner))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"));
            mvc.perform(as(get(ROOMS + "/" + unfinished.get("roomId").asLong() + "/result"), owner))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"));
        }

        private void closeForRetention(long roomId) {
            db.update("UPDATE real_rooms SET status = 'CLOSED', closed_at = now() - interval '8 days' WHERE id = ?",
                    roomId);
        }
    }

    @Nested
    @DisplayName("UIR-REAL-01")
    class RoomApi {

        @Test
        @DisplayName("UIR-REAL-01 세 템플릿의 회차와 난이도 옵션을 반환한다")
        void templates_returnsScheduleAndOptions() throws Exception {
            var result = mvc.perform(as(get(TEMPLATES), owner))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.templates[*].templateId")
                            .value(contains("last-train", "new-year-orchestra", "wave-band")))
                    .andExpect(jsonPath("$.data.templates[*].flow").value(contains("nol", "melon", "yes24")))
                    .andExpect(jsonPath("$.data.seatOptions[*].seatCount")
                            .value(contains(300, 500, 1000, 3000, 5000, 10000)))
                    .andExpect(jsonPath("$.data.botOptions").value(contains(1000, 3000)))
                    .andExpect(jsonPath("$.data.waitOptions").value(contains(1, 3, 5)))
                    .andExpect(jsonPath("$.data.defaultWaitMinutes").value(5));
            for (int i = 0; i < 3; i++) {
                String template = "$.data.templates[" + i + "]";
                result.andExpect(jsonPath(template + ".rounds[*].round").value(contains(1, 2, 3)))
                        .andExpect(jsonPath(template + ".rounds[*].startsAt").value(contains(
                                "2027-01-15T19:00:00+09:00", "2027-01-16T18:00:00+09:00",
                                "2027-01-17T17:00:00+09:00")))
                        .andExpect(jsonPath(template + ".imageUrl").value(nullValue()));
            }
        }

        @Test
        @DisplayName("UIR-REAL-01 방 생성은 201과 브리핑 및 오픈 시각을 반환한다")
        void create_returnsBriefingAndTimes() throws Exception {
            Instant before = Instant.now();
            var room = createRoom(owner, VALID_REQUEST.replace(",\"waitMinutes\":1", ""));
            Instant after = Instant.now();
            Instant openAt = Instant.parse(room.get("openAt").asText());
            assertThat(openAt).isBetween(before.plusSeconds(299), after.plusSeconds(301));
            assertThat(Duration.between(openAt, Instant.parse(room.get("expiresAt").asText())))
                    .isEqualTo(Duration.ofMinutes(30));
            assertThat(room.get("status").asText()).isEqualTo("WAITING");
            assertThat(room.get("roomId").asLong()).isPositive();
            assertThat(room.get("concertId").asLong()).isPositive();
            var briefing = room.get("briefing");
            assertThat(briefing.get("title").asText()).isEqualTo("노을빛 소년단 2027 투어 〈LAST TRAIN〉");
            assertThat(briefing.get("artist").asText()).isEqualTo("노을빛 소년단");
            assertThat(briefing.get("venue").asText()).isEqualTo("KSPO DOME");
            assertThat(briefing.get("seats").asInt()).isEqualTo(300);
            assertThat(briefing.get("competitors").asInt()).isEqualTo(1001);
            assertThat(briefing.get("targetRound").asInt()).isBetween(1, 3);
            assertThat(briefing.get("targetZone").asText()).isNotEqualTo(briefing.get("fallbackZone").asText());
        }

        @Test
        @DisplayName("UIR-REAL-01 활성 방이 있으면 409 REAL_ROOM_ACTIVE를 반환한다")
        void create_rejectsActiveRoom() throws Exception {
            createRoom(owner);
            mvc.perform(as(createRequest(VALID_REQUEST), owner))
                    .andExpect(status().isConflict())
                    .andExpect(jsonPath("$.code").value("REAL_ROOM_ACTIVE"));
        }

        @Test
        @DisplayName("UIR-REAL-01 비로그인으로 실전 API를 호출하면 401을 반환한다")
        void realEndpoints_requireAuthentication() throws Exception {
            for (var request : List.of(get(TEMPLATES), createRequest(VALID_REQUEST), get(ROOMS + "/active"),
                    get(ROOMS + "/1"), get(ROOMS + "/1/result"))) {
                mvc.perform(request).andExpect(status().isUnauthorized());
            }
        }

        @Test
        @DisplayName("UIR-REAL-01 잘못된 템플릿과 옵션은 400을 반환한다")
        void create_rejectsInvalidInput() throws Exception {
            for (String request : List.of(VALID_REQUEST.replace("last-train", "absent"),
                    VALID_REQUEST.replace("300,", "301,"), VALID_REQUEST.replace("1000", "2000"),
                    VALID_REQUEST.replace(":1}", ":2}"), VALID_REQUEST.replace("300,", "\"300\","),
                    VALID_REQUEST.replace("300,", "300.5,"), VALID_REQUEST.replace(":1}", ":null}"),
                    VALID_REQUEST.replace("300,", "3000000000,"), VALID_REQUEST.replace("\"last-train\"", "1"),
                    "[]", "{}", "{")) {
                mvc.perform(as(createRequest(request), owner)).andExpect(status().isBadRequest());
            }
        }

        @Test
        @DisplayName("UIR-REAL-01 방과 결과는 소유자만 읽고 타인과 없는 방에는 404를 반환한다")
        void detailAndResult_requireOwnership() throws Exception {
            long room = createRoom(owner).get("roomId").asLong();
            long other = createUser("other@example.test");
            for (String suffix : List.of("", "/result")) {
                mvc.perform(as(get(ROOMS + "/" + room + suffix), owner)).andExpect(status().isOk());
                mvc.perform(as(get(ROOMS + "/" + room + suffix), other)).andExpect(status().isNotFound());
                mvc.perform(as(get(ROOMS + "/999999" + suffix), owner)).andExpect(status().isNotFound());
            }
        }

        @Test
        @DisplayName("UIR-REAL-01 결과 API는 좌석 확보 매진 미완료의 필드와 null을 반환한다")
        void result_returnsAllOutcomes() throws Exception {
            var room = createRoom(owner);
            String path = ROOMS + "/" + room.get("roomId").asLong() + "/result";
            var unfinished = mvc.perform(as(get(path), owner))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("NOT_FINISHED"))
                    .andExpect(jsonPath("$.data.realCount").value(1))
                    .andExpect(jsonPath("$.data.botCount").value(1000));
            for (String field : List.of("clickMs", "queuePosition", "queueTotal", "estimatedQueueWaitSeconds", "seat", "totalMs")) {
                unfinished.andExpect(jsonPath("$.data." + field).value(nullValue()));
            }

            long concert = room.get("concertId").asLong();
            db.update("UPDATE concerts SET available_seats = 0, status = 'SOLD_OUT' WHERE id = ?", concert);
            db.update("""
                    INSERT INTO real_room_entries (room_id, user_id, click_ms, queue_position, queue_total)
                    VALUES (?, ?, 214, 17, 1001)
                    """, room.get("roomId").asLong(), owner);
            mvc.perform(as(get(path), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"))
                    .andExpect(jsonPath("$.data.clickMs").value(214))
                    .andExpect(jsonPath("$.data.queuePosition").value(17))
                    .andExpect(jsonPath("$.data.queueTotal").value(1001))
                    .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(nullValue()))
                    .andExpect(jsonPath("$.data.seat").value(nullValue()))
                    .andExpect(jsonPath("$.data.totalMs").value(nullValue()));

            db.update("UPDATE real_room_entries SET estimated_queue_wait_seconds = 2 WHERE room_id = ?",
                    room.get("roomId").asLong());
            mvc.perform(as(get(path), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("SOLD_OUT"))
                    .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(2));

            db.update("UPDATE concerts SET available_seats = 1 WHERE id = ?", concert);
            recordBooking(room, owner);
            mvc.perform(as(get(path), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.outcome").value("SUCCESS"))
                    .andExpect(jsonPath("$.data.clickMs").value(214))
                    .andExpect(jsonPath("$.data.queuePosition").value(17))
                    .andExpect(jsonPath("$.data.queueTotal").value(1001))
                    .andExpect(jsonPath("$.data.estimatedQueueWaitSeconds").value(2))
                    .andExpect(jsonPath("$.data.seat.grade").value("VIP"))
                    .andExpect(jsonPath("$.data.seat.section").value("VIP"))
                    .andExpect(jsonPath("$.data.seat.row").value("1"))
                    .andExpect(jsonPath("$.data.seat.number").value(1))
                    .andExpect(jsonPath("$.data.totalMs").value(1250));
        }

        @Test
        @DisplayName("UIR-REAL-01 활성 방 조회는 본인의 WAITING 또는 OPEN 방을 200으로 반환한다")
        void active_returnsWaitingAndOpen() throws Exception {
            int id = createRoom(owner).get("roomId").asInt();
            var active = get(ROOMS + "/active");
            mvc.perform(as(active, owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.roomId").value(id))
                    .andExpect(jsonPath("$.data.status").value("WAITING"));
            Instant now = Instant.now();
            setRoomTimes(id, now.minusSeconds(1), now.plusSeconds(60));
            mvc.perform(as(get(ROOMS + "/active"), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.roomId").value(id))
                    .andExpect(jsonPath("$.data.status").value("OPEN"));
        }

        @Test
        @DisplayName("UIR-REAL-01 활성 방이 없으면 다른 사용자의 방과 닫힌 방을 제외하고 본문 없이 204를 반환한다")
        void active_returnsEmptyForClosedOrOtherRooms() throws Exception {
            var room = createRoom(owner);
            var other = createUser("other@example.test");
            mvc.perform(as(get(ROOMS + "/active"), other))
                    .andExpect(status().isNoContent()).andExpect(content().string(""));
            db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE id = ?", room.get("roomId").asLong());
            mvc.perform(as(get(ROOMS + "/active"), owner))
                    .andExpect(status().isNoContent()).andExpect(content().string(""));
        }

        @Test
        @DisplayName("UIR-REAL-01 실전 오류 코드를 추가해도 기존 오류 응답 필드를 유지한다")
        void codedError_preservesCommonFields() throws Exception {
            mvc.perform(as(createRequest(VALID_REQUEST.replace("300,", "3000,")), owner))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false))
                    .andExpect(jsonPath("$.data").value(nullValue()))
                    .andExpect(jsonPath("$.message").value("선택한 좌석 수는 아직 열리지 않았습니다"))
                    .andExpect(jsonPath("$.code").value("REAL_SEATS_LOCKED"));
            mvc.perform(as(createRequest("{}"), owner))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false))
                    .andExpect(jsonPath("$.data").value(nullValue())).andExpect(jsonPath("$.message").isString())
                    .andExpect(jsonPath("$.code").doesNotHaveJsonPath());
        }
    }

    @Nested
    @DisplayName("UIR-REAL-10")
    class SeatLimits {

        @Test
        @DisplayName("UIR-REAL-10 기본 상한을 넘는 좌석 옵션을 비활성으로 반환한다")
        void templates_disablesLargerSeatOptions() throws Exception {
            mvc.perform(as(get(TEMPLATES), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.seatOptions[*].available")
                            .value(contains(true, true, true, false, false, false)));
        }

        @Test
        @DisplayName("UIR-REAL-10 잠긴 좌석 옵션은 400 REAL_SEATS_LOCKED를 반환한다")
        void create_rejectsLockedSeatOptions() throws Exception {
            for (int seats : List.of(3000, 5000, 10000)) {
                mvc.perform(as(createRequest(VALID_REQUEST.replace("300,", seats + ",")), owner))
                        .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("REAL_SEATS_LOCKED"));
            }
        }

    }

    @Nested
    @DisplayName("UIR-REAL-10")
    @TestPropertySource(properties = "real.max-open-seats=3000")
    class RaisedSeatLimit {

        @Test
        @DisplayName("UIR-REAL-10 좌석 상한 설정을 올리면 해당 옵션이 열린다")
        void raisedLimit_unlocksMatchingOption() throws Exception {
            mvc.perform(as(get(TEMPLATES), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.seatOptions[*].available")
                            .value(contains(true, true, true, true, false, false)));
            assertThat(createRoom(owner, VALID_REQUEST.replace("300,", "3000,"))
                    .get("briefing").get("seats").asInt()).isEqualTo(3000);
        }
    }
}
