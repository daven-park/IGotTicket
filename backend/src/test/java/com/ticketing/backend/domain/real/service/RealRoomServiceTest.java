package com.ticketing.backend.domain.real.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.service.ConcertService;
import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.domain.real.config.RealPublicProperties;
import com.ticketing.backend.domain.real.dto.RealRoomCreateRequest;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import org.flywaydb.core.Flyway;
import org.hibernate.exception.ConstraintViolationException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.postgresql.PostgreSQLContainer;

import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class RealRoomServiceTest extends RealModeTestSupport {

    private static final Instant NOW = Instant.parse("2028-01-01T00:00:00Z");

    @MockitoBean(name = "realClock") Clock clock;
    @Autowired RealRoomScheduler scheduler;
    long owner;

    @BeforeEach
    void setUp() {
        when(clock.instant()).thenReturn(NOW);
        owner = createUser("owner@example.test");
    }

    @Test
    @DisplayName("UIR-MK-26 carries the template attributes into the room briefing")
    void detail_carriesTemplateAttributesIntoBriefing() throws Exception {
        var mapper = new ObjectMapper();
        var templatesResponse = mvc.perform(as(get(TEMPLATES), owner))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        for (var template : mapper.readTree(templatesResponse).path("data").path("templates")) {
            String templateId = template.path("templateId").asText();
            long userId = createUser(templateId + "@example.test");
            var room = createRoom(userId, VALID_REQUEST.replace("last-train", templateId));
            var detailResponse = mvc.perform(as(get(ROOMS + "/" + room.path("roomId").asLong()), userId))
                    .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
            var briefing = mapper.readTree(detailResponse).path("data").path("briefing");

            assertThat(briefing.path("templateId").asText()).isEqualTo(templateId);
            for (String field : List.of("exclusiveSale", "intermissionMinutes")) {
                assertThat(briefing.get(field)).as("%s briefing %s", templateId, field)
                        .isNotNull().isEqualTo(template.get(field));
            }
        }
    }

    @Test
    @DisplayName("Room creation preserves unrelated data integrity failures")
    void create_propagatesUnrelatedDatabaseFailures() {
        var rooms = mock(RealRoomRepository.class);
        var concertService = mock(ConcertService.class);
        var service = new RealRoomService(new RealTemplateCatalog(1000), rooms, mock(RealRoomEntryRepository.class),
                mock(ConcertRepository.class), concertService, clock,
                new RealPublicProperties(false, 30, 30), mock(PointsService.class), mock(RealBetService.class));
        when(concertService.createConcert(any(), eq(ConcertKind.REAL))).thenReturn(
                new ConcertResponse(1L, "Title", "Artist", "Venue", LocalDateTime.of(2027, 1, 15, 19, 0),
                        300, 300, 121000, null, "AVAILABLE"));

        var wrongConstraint = new ConstraintViolationException("Other constraint",
                new SQLException("Constraint violation", "23505"), "other_constraint");
        var request = new RealRoomCreateRequest("last-train", 300, 1000, 1);
        for (var failure : List.of(new DataIntegrityViolationException("Database rejected the row"),
                new DataIntegrityViolationException("Database rejected the row", wrongConstraint))) {
            doThrow(failure).when(rooms).saveAndFlush(any());
            assertThatThrownBy(() -> service.createRoom(owner, request)).isSameAs(failure);
        }
    }

    @Nested
    @DisplayName("UIR-REAL-01")
    class Creation {

        @Test
        @DisplayName("UIR-REAL-01 목표 회차 공연 하나와 요청한 구역별 좌석을 만든다")
        void create_persistsConcertAndSeatPlans() throws Exception {
            for (int count : List.of(300, 500)) {
                var room = createRoom(createUser("owner" + count + "@example.test"),
                        VALID_REQUEST.replace("300,", count + ","));
                long concert = room.get("concertId").asLong();
                var briefing = room.get("briefing");
                int targetRound = briefing.get("targetRound").asInt();
                LocalDateTime startsAt = OffsetDateTime.parse(
                        briefing.get("rounds").get(targetRound - 1).get("startsAt").asText()).toLocalDateTime();

                assertThat(db.queryForObject("SELECT concert_date FROM concerts WHERE id = ?",
                        LocalDateTime.class, concert)).isEqualTo(startsAt);
                assertThat(db.queryForMap("SELECT total_seats, available_seats, status FROM concerts WHERE id = ?", concert))
                        .containsEntry("total_seats", count).containsEntry("available_seats", count)
                        .containsEntry("status", "AVAILABLE");
                int seatsPerRow = count == 300 ? 10 : 20;
                assertThat(db.queryForList("""
                        SELECT section, grade, price, count(*) AS seats, max(seat_number) AS row_size,
                               max(CAST(seat_row AS int)) AS final_row, min(seat_number) AS first_number,
                               min(CAST(seat_row AS int)) AS first_row
                        FROM seats WHERE concert_id = ? AND status = 'AVAILABLE'
                        GROUP BY section, grade, price ORDER BY section
                        """, concert)).hasSize(7).allSatisfy(zone -> {
                    String section = (String) zone.get("section");
                    int zoneSize = count * (section.equals("VIP") ? 10 : 15) / 100;
                    String grade = section.equals("VIP") ? "VIP" : ("EF".contains(section) ? "S" : "R");
                    int price = switch (grade) {
                        case "VIP" -> 165000;
                        case "R" -> 143000;
                        default -> 121000;
                    };
                    assertThat(zone).containsEntry("grade", grade).containsEntry("price", price)
                            .containsEntry("seats", (long) zoneSize).containsEntry("row_size", seatsPerRow)
                            .containsEntry("final_row", Math.ceilDiv(zoneSize, seatsPerRow))
                            .containsEntry("first_number", 1).containsEntry("first_row", 1);
                });
            }
            assertThat(db.queryForObject("SELECT count(*) FROM concerts", Integer.class)).isEqualTo(2);
        }

        @Test
        @DisplayName("UIR-REAL-01 고정 회차가 과거여도 내부 방 생성은 REAL 공연을 저장한다")
        void create_acceptsPastTemplateRound() throws Exception {
            long concert = createRoom(owner).get("concertId").asLong();
            assertThat(db.queryForMap("SELECT kind, concert_date FROM concerts WHERE id = ?", concert))
                    .containsEntry("kind", "REAL")
                    .satisfies(row -> assertThat(((Timestamp) row.get("concert_date")).toLocalDateTime())
                            .isBefore(LocalDateTime.of(2028, 1, 1, 0, 0)));
        }

        @Test
        @DisplayName("UIR-REAL-01 같은 시드는 같은 목표 회차와 서로 다른 두 구역을 만든다")
        void mission_isDeterministic() {
            for (long seed : List.of(Long.MIN_VALUE, 0L, 23L, Long.MAX_VALUE)) {
                var first = RealMission.fromSeed(seed);
                assertThat(first).isEqualTo(RealMission.fromSeed(seed));
                assertThat(first.round()).isBetween(1, 3);
                assertThat(first.targetZone()).isIn(RealMission.ZONES).isNotEqualTo(first.fallbackZone());
                assertThat(first.fallbackZone()).isIn(RealMission.ZONES);
            }
        }

        @Test
        @DisplayName("UIR-REAL-01 동시 방 생성은 활성 방 한 건만 저장한다")
        void create_concurrentlyPersistsJustOneRoom() throws Exception {
            var start = new CountDownLatch(1);
            try (var executor = Executors.newFixedThreadPool(2)) {
                Callable<Integer> create = () -> {
                    start.await();
                    return mvc.perform(as(createRequest(VALID_REQUEST), owner)).andReturn().getResponse().getStatus();
                };
                var first = executor.submit(create);
                var second = executor.submit(create);
                start.countDown();
                assertThat(List.of(first.get(30, TimeUnit.SECONDS), second.get(30, TimeUnit.SECONDS)))
                        .containsExactlyInAnyOrder(201, 409);
            }
            assertThat(db.queryForObject("SELECT count(*) FROM real_rooms", Integer.class)).isEqualTo(1);
            assertThat(db.queryForObject("SELECT count(*) FROM concerts", Integer.class)).isEqualTo(1);
            assertThat(db.queryForObject("SELECT count(*) FROM seats", Integer.class)).isEqualTo(300);
        }

        @Test
        @DisplayName("UIR-REAL-01 V9는 기존 공연을 NORMAL로 두고 BOT 계정 1000개를 추가한다")
        void migration_preservesLegacyConcertsAndSeedsBots() {
            try (var postgres = new PostgreSQLContainer("postgres:16")) {
                postgres.start();
                var source = new DriverManagerDataSource(postgres.getJdbcUrl(),
                        postgres.getUsername(), postgres.getPassword());
                var migrationDb = new JdbcTemplate(source);
                Flyway.configure().dataSource(source).target("8").load().migrate();
                int legacyConcerts = migrationDb.queryForObject("SELECT count(*) FROM concerts", Integer.class);
                assertThat(legacyConcerts).isPositive();
                migrationDb.update("""
                        INSERT INTO users (email, password, name, role, created_at, updated_at)
                        VALUES ('real-bot-1@bots.invalid', '!', 'Existing Member', 'USER', now(), now())
                        """);
                Flyway.configure().dataSource(source).load().migrate();

                assertThat(migrationDb.queryForObject("SELECT count(*) FROM concerts WHERE kind = 'NORMAL'", Integer.class))
                        .isEqualTo(legacyConcerts);
                assertThat(migrationDb.queryForObject("SELECT count(*) FROM users WHERE role = 'BOT'", Integer.class))
                        .isEqualTo(1000);
                assertThat(migrationDb.queryForObject("SELECT role FROM users WHERE email = 'real-bot-1@bots.invalid'",
                        String.class)).isEqualTo("USER");
            }
        }
    }

    @Nested
    @DisplayName("UIR-REAL-09")
    class Expiry {

        @Test
        @DisplayName("UIR-REAL-09 만료된 방을 닫고 공연 좌석 예매와 결과를 보존한다")
        void expire_preservesRoomData() throws Exception {
            var room = createRoom(owner);
            long id = room.get("roomId").asLong();
            long concert = room.get("concertId").asLong();
            long seat = recordBooking(room, owner);

            when(clock.instant()).thenReturn(Instant.parse(room.get("openAt").asText()));
            scheduler.refreshStatuses();
            assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, id))
                    .isEqualTo("OPEN");

            when(clock.instant()).thenReturn(Instant.parse(room.get("expiresAt").asText()));
            scheduler.refreshStatuses();

            assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, id))
                    .isEqualTo("CLOSED");
            assertThat(db.queryForObject("SELECT count(*) FROM concerts WHERE id = ?", Integer.class, concert))
                    .isEqualTo(1);
            assertThat(db.queryForObject("SELECT count(*) FROM seats WHERE concert_id = ?", Integer.class, concert))
                    .isEqualTo(300);
            assertThat(db.queryForObject("SELECT status FROM seats WHERE id = ?", String.class, seat)).isEqualTo("SOLD");
            assertThat(db.queryForObject("SELECT status FROM bookings WHERE seat_id = ?", String.class, seat))
                    .isEqualTo("CONFIRMED");
            assertThat(db.queryForObject("SELECT booked_seat_id FROM real_room_entries WHERE room_id = ?", Long.class, id))
                    .isEqualTo(seat);
        }

        @Test
        @DisplayName("UIR-REAL-09 닫힌 방을 조회하고 새 방을 만들 수 있다")
        void closedRoom_canBeReadAndReplaced() throws Exception {
            var room = createRoom(owner);
            long id = room.get("roomId").asLong();
            when(clock.instant()).thenReturn(Instant.parse(room.get("expiresAt").asText()));
            mvc.perform(as(get(ROOMS + "/" + id), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.status").value("CLOSED"));
            mvc.perform(as(get(ROOMS + "/active"), owner)).andExpect(status().isNoContent());
            assertThat(createRoom(owner).get("roomId").asLong()).isNotEqualTo(id);
            assertThat(db.queryForObject("SELECT status FROM real_rooms WHERE id = ?", String.class, id))
                    .isEqualTo("CLOSED");
            mvc.perform(as(get(ROOMS + "/" + id), owner)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.status").value("CLOSED"));
            mvc.perform(as(get(ROOMS + "/" + id + "/result"), owner)).andExpect(status().isOk());
        }
    }
}
