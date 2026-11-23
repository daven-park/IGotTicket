package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.entity.PracticeResult;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.repository.PracticeResultRepository;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.domain.practice.service.PracticeSubmissionLimitException;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;
import org.springframework.boot.jdbc.test.autoconfigure.AutoConfigureTestDatabase;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.postgresql.PostgreSQLContainer;

import java.util.UUID;

import static org.assertj.core.api.Assertions.*;

@DataJpaTest(properties = {"spring.jpa.hibernate.ddl-auto=validate", "spring.jpa.show-sql=false"})
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PracticeService.class)
@DisplayName("PRAC-BE-02 게임 전용 PostgreSQL 스키마")
class PracticeRepositoryTest {
    // IntegrationTestSupport의 PostgreSQL 16·DynamicPropertySource 패턴을 slice에 적용한다.
    // 그 기반 클래스의 @SpringBootTest는 @DataJpaTest와 함께 사용할 수 없다.
    static final PostgreSQLContainer postgres = new PostgreSQLContainer("postgres:16")
            .withDatabaseName("practice_test").withUsername("practice_test")
            .withPassword(UUID.randomUUID().toString());

    static { postgres.start(); }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired PracticeResultRepository results;
    @Autowired PracticeBestRepository bests;
    @Autowired JdbcTemplate jdbc;
    @Autowired EntityManager entityManager;
    @Autowired PracticeService service;

    @Test
    @DisplayName("예매 사용자 FK 없이 결과의 모든 값과 생성 시간을 저장·조회한다")
    void resultWithoutBookingReferences() {
        var result = results.saveAndFlush(PracticeResult.builder().userId(999L).mode("practice")
                .siteId("basic").venueId("kspo-dome").reachedRound(3).totalMs(12000L).build());
        var found = results.findById(result.getId()).orElseThrow();
        assertThat(found.getUserId()).isEqualTo(999L);
        assertThat(found.getMode()).isEqualTo("practice");
        assertThat(found.getSiteId()).isEqualTo("basic");
        assertThat(found.getVenueId()).isEqualTo("kspo-dome");
        assertThat(found.getReachedRound()).isEqualTo(3);
        assertThat(found.getTotalMs()).isEqualTo(12000L);
        assertThat(found.getCreatedAt()).isNotNull();
    }

    @Test
    @DisplayName("챌린지 null 공연장 최고 기록과 갱신 시간을 조회한다")
    void challengeBestCanHaveNullVenue() {
        bests.saveAndFlush(best("challenge", null));
        var found = bests.findByUserIdAndModeAndSiteIdAndVenueId(999L, "challenge", "basic", null).orElseThrow();
        assertThat(found.getReachedRound()).isEqualTo(3);
        assertThat(found.getTotalMs()).isEqualTo(12000L);
        assertThat(found.getUpdatedAt()).isNotNull();
    }

    @ParameterizedTest
    @ValueSource(strings = {"practice", "challenge"})
    @DisplayName("연습과 챌린지 null 키 모두 최고 기록 중복을 거부한다")
    void bestKeyIsUniqueIncludingNull(String mode) {
        String venue = mode.equals("challenge") ? null : "kspo-dome";
        bests.saveAndFlush(best(mode, venue));
        assertThatThrownBy(() -> bests.saveAndFlush(best(mode, venue)))
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    @DisplayName("더 좋은 점수만 도메인 메서드로 갱신하고 동일 키를 보존한다")
    void updateBetterBestInPlace() {
        var best = bests.saveAndFlush(best("practice", "kspo-dome"));
        assertThat(best.improveIfBetter(4, 90000L)).isTrue();
        assertThat(best.improveIfBetter(4, 89000L)).isTrue();
        assertThat(best.improveIfBetter(4, 89000L)).isFalse();
        assertThat(best.improveIfBetter(4, 90000L)).isFalse();
        assertThat(best.improveIfBetter(3, 1L)).isFalse();
        bests.flush();
        entityManager.clear();
        assertThat(bests.count()).isEqualTo(1);
        assertThat(bests.findById(best.getId()).orElseThrow().getTotalMs()).isEqualTo(89000L);
    }

    @ParameterizedTest
    @ValueSource(strings = {"practice_result", "practice_best"})
    @DisplayName("두 테이블 모두 잘못된 mode를 DB CHECK로 거부한다")
    void rejectsInvalidMode(String table) {
        String timestamp = table.equals("practice_result") ? "created_at" : "updated_at";
        assertThatThrownBy(() -> jdbc.update("INSERT INTO " + table
                + " (user_id,mode,site_id,venue_id,reached_round,total_ms," + timestamp + ")"
                + " VALUES (999,'invalid','basic',NULL,1,1,CURRENT_TIMESTAMP)"))
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    @DisplayName("예매 FK 없이 명세의 랭킹/사용자 인덱스를 가진다")
    void schemaHasIndexesAndNoForeignKeys() {
        assertThat(jdbc.queryForObject("SELECT count(*) FROM information_schema.table_constraints "
                + "WHERE table_name IN ('practice_result','practice_best') AND constraint_type='FOREIGN KEY'", Integer.class)).isZero();
        var indexes = jdbc.queryForList("SELECT indexdef FROM pg_indexes WHERE tablename='practice_result'", String.class);
        assertThat(indexes).anyMatch(value -> value.contains("mode, site_id, venue_id, reached_round DESC, total_ms"));
        assertThat(indexes).anyMatch(value -> value.contains("(user_id)"));
        assertThat(bests.lockUser(999L)).isEqualTo(1);
    }

    @Test
    @DisplayName("실제 트랜잭션 제출은 결과 이력을 보존하며 최고 기록만 갱신한다")
    void servicePersistsResultsAndOneBest() {
        var first = new PracticeResultRequest("challenge", "basic", null, 3, 30000L);
        assertThat(service.submit(42L, first).bestUpdated()).isTrue();
        assertThat(service.submit(42L, new PracticeResultRequest("challenge", "basic", null, 3, 29000L)).bestUpdated()).isTrue();
        assertThat(service.submit(42L, new PracticeResultRequest("challenge", "basic", null, 2, 1L)).bestUpdated()).isFalse();
        bests.flush();
        entityManager.clear();
        assertThat(results.count()).isEqualTo(3);
        assertThat(bests.count()).isEqualTo(1);
        var best = bests.findByUserIdAndModeAndSiteIdAndVenueId(42L, "challenge", "basic", null).orElseThrow();
        assertThat(best.getReachedRound()).isEqualTo(3);
        assertThat(best.getTotalMs()).isEqualTo(29000L);
    }

    @Test
    @DisplayName("실제 DB 제출 제한은 사용자별로 분리되며 초과 결과를 저장하지 않는다")
    void databaseSubmissionLimitIsPerUser() {
        var request = new PracticeResultRequest("practice", "basic", "kspo-dome", 1, 1000L);
        for (int submission = 0; submission < 10; submission++) service.submit(42L, request);
        assertThat(service.submit(43L, request).bestUpdated()).isTrue();
        assertThatThrownBy(() -> service.submit(42L, request)).isInstanceOf(PracticeSubmissionLimitException.class);
        assertThat(results.count()).isEqualTo(11);
        assertThat(bests.count()).isEqualTo(2);
    }

    private PracticeBest best(String mode, String venue) {
        return PracticeBest.builder().userId(999L).mode(mode).siteId("basic").venueId(venue)
                .reachedRound(3).totalMs(12000L).build();
    }
}
