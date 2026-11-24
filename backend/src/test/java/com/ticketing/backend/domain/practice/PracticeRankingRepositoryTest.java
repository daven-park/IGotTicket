package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import java.time.LocalDateTime;
import static org.assertj.core.api.Assertions.assertThat;

@DisplayName("PRAC-15/16 PostgreSQL 최고 기록 조회")
class PracticeRankingRepositoryTest extends PracticePostgresTestSupport {
    @Autowired PracticeBestRepository bests;
    @Autowired JdbcTemplate jdbc;
    @Autowired EntityManager entityManager;

    @Test
    @DisplayName("모드·사이트·공연장별 라운드 내림·시간 오름·동점 사용자 순 상위 N")
    void rankingOrderLimitAndGroup() {
        save(101L, "practice", "basic", "kspo-dome", 3, 3000);
        save(102L, "practice", "basic", "kspo-dome", 4, 9000);
        save(103L, "practice", "basic", "kspo-dome", 3, 2000);
        save(104L, "practice", "basic", "kspo-dome", 3, 2000);
        save(105L, "practice", "nol", "kspo-dome", 99, 1);
        save(106L, "practice", "basic", "olympic-hall", 99, 1);
        save(107L, "challenge", "basic", null, 99, 1);
        var ranked = bests.findRanking("practice", "basic", "kspo-dome", null, 3);
        assertThat(ranked).extracting(PracticeBest::getUserId).containsExactly(102L, 103L, 104L);
        assertThat(bests.findRanking("practice", "basic", "kspo-dome", null, 1)).hasSize(1);
        assertThat(jdbc.queryForList("SELECT indexname FROM pg_indexes WHERE tablename='practice_best'", String.class))
                .contains("idx_practice_best_ranking");
    }

    @Test
    @DisplayName("챌린지 null 그룹은 다른 사이트와 연습 기록을 섞지 않는다")
    void challengeNullGroup() {
        save(101L, "challenge", "nol", null, 2, 1000);
        save(102L, "challenge", "nol", null, 3, 9000);
        save(103L, "challenge", "basic", null, 99, 1);
        save(104L, "practice", "nol", "kspo-dome", 99, 1);
        assertThat(bests.findRanking("challenge", "nol", null, null, 10))
                .extracting(PracticeBest::getUserId).containsExactly(102L, 101L);
    }

    @Test
    @DisplayName("갱신 시간 경계는 포함하고 이전 기록은 기간 랭킹에서 제외한다")
    void rankingPeriodBoundary() {
        save(101L, "practice", "basic", "kspo-dome", 99, 1);
        save(102L, "practice", "basic", "kspo-dome", 2, 1000);
        var cutoff = LocalDateTime.of(2026, 11, 23, 0, 0);
        jdbc.update("UPDATE practice_best SET updated_at=? WHERE user_id=?", cutoff.minusSeconds(1), 101L);
        jdbc.update("UPDATE practice_best SET updated_at=? WHERE user_id=?", cutoff, 102L);
        entityManager.clear();
        assertThat(bests.findRanking("practice", "basic", "kspo-dome", cutoff, 10))
                .extracting(PracticeBest::getUserId).containsExactly(102L);
    }

    @Test
    @DisplayName("내 기록은 지정 사용자만 모든 그룹에서 조회한다")
    void recordsAreUserScoped() {
        save(101L, "practice", "basic", "kspo-dome", 3, 3000);
        save(101L, "challenge", "nol", null, 6, 9000);
        save(102L, "practice", "basic", "kspo-dome", 99, 1);
        assertThat(bests.findAllByUserId(101L)).hasSize(2).allMatch(best -> best.getUserId().equals(101L));
        assertThat(bests.findAllByUserId(999L)).isEmpty();
    }

    private void save(Long userId, String mode, String site, String venue, int round, long totalMs) {
        bests.saveAndFlush(PracticeBest.builder().userId(userId).mode(mode).siteId(site).venueId(venue)
                .reachedRound(round).totalMs(totalMs).build());
    }
}
