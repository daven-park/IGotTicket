package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.dto.PracticeRankingEntry;
import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

class PracticeRankingWeeklyTest extends PracticePostgresTestSupport {
    private static final Instant NOW = Instant.parse("2026-12-16T01:00:00Z");

    @Autowired JdbcTemplate jdbc;
    @Autowired PracticeBestRepository bests;

    @Test
    @DisplayName("UIR-MK-24 ranks the best result per user within the current KST week")
    void ranksWeeklySubmissions() {
        String monday = "2026-12-14T00:30:00";
        result(41, "challenge", "basic", null, 9, 900, "2026-12-13T14:59:59.999999");
        result(41, "challenge", "basic", null, 3, 100, monday);
        result(41, "challenge", "basic", null, 4, 700, monday);
        result(41, "challenge", "basic", null, 4, 600, monday);
        result(42, "challenge", "basic", null, 4, 600, monday);
        result(43, "challenge", "basic", null, 4, 500, monday);
        result(44, "challenge", "basic", null, 8, 100, "2026-12-16T01:00:00.000001");

        var now = NOW.plusNanos(999);
        var response = queries(now, ZoneOffset.UTC).getRanking(
                new PracticeRankingQuery("challenge", "basic", null, "WEEK_KST", 5));
        assertThat(response.period()).isEqualTo("WEEK_KST");
        assertThat(response.generatedAt()).isEqualTo(now);
        assertThat(response.items()).containsExactly(
                new PracticeRankingEntry(1, "player-43", 4, 500),
                new PracticeRankingEntry(2, "player-41", 4, 600),
                new PracticeRankingEntry(3, "player-42", 4, 600));
        assertThat(response.me()).isNull();
    }

    @Test
    @DisplayName("UIR-MK-24 starts the week at Monday 00:00 KST")
    void startsAtKstMondayMidnight() {
        ZoneId seoul = ZoneId.of("Asia/Seoul");
        result(41, "challenge", "basic", null, 5, 500, "2026-12-13T23:59:59.999999");
        result(42, "challenge", "basic", null, 4, 500, "2026-12-14T00:00:00");
        var query = new PracticeRankingQuery("challenge", "basic", null, "WEEK_KST", 5);

        assertThat(queries(Instant.parse("2026-12-13T14:59:59.999999Z"), seoul).getRanking(query).items())
                .extracting(PracticeRankingEntry::nickname).containsExactly("player-41");
        assertThat(queries(Instant.parse("2026-12-13T15:00:00Z"), seoul).getRanking(query).items())
                .extracting(PracticeRankingEntry::nickname).containsExactly("player-42");
    }

    @Test
    @DisplayName("UIR-MK-24 returns my weekly rank in the same scope and period")
    void returnsPersonalRankInWeeklyScope() {
        String monday = "2026-12-14T00:30:00";
        result(41, "practice", "basic", "kspo-dome", 5, 500, monday);
        result(42, "practice", "basic", "kspo-dome", 4, 500, monday);
        result(42, "practice", "basic", "kspo-dome", 9, 500, "2026-12-13T14:00:00");
        result(42, "practice", "nol", "kspo-dome", 9, 500, monday);
        result(42, "practice", "basic", "gocheok-skydome", 9, 500, monday);
        result(42, "challenge", "basic", null, 9, 500, monday);
        var service = queries(NOW, ZoneOffset.UTC);
        var query = new PracticeRankingQuery("practice", "basic", "kspo-dome", "WEEK_KST", 1);

        var ranking = service.getRanking(query, 42L);
        assertThat(ranking.items()).containsExactly(new PracticeRankingEntry(1, "player-41", 5, 500));
        assertThat(ranking.me()).isEqualTo(new PracticeRankingEntry(2, "player-42", 4, 500));
        assertThat(service.getRanking(query, 41L).me()).isEqualTo(ranking.items().getFirst());
        assertThat(service.getRanking(query, 43L).me()).isNull();
        assertThat(service.getRanking(query).items()).isEqualTo(ranking.items());
    }

    @Test
    @DisplayName("UIR-MK-24 keeps the existing ALL DAILY and WEEKLY periods unchanged")
    void preservesLegacyPeriods() {
        best(41, 9, "2026-12-13T23:00:00");
        best(42, 8, "2026-12-14T00:00:00");
        best(43, 7, "2026-12-16T00:00:00");
        result(44, "challenge", "basic", null, 10, 100, "2026-12-16T00:00:00");

        assertLegacyPeriod("ALL", List.of("player-41", "player-42", "player-43"));
        assertLegacyPeriod("DAILY", List.of("player-43"));
        assertLegacyPeriod("WEEKLY", List.of("player-42", "player-43"));
    }

    private void assertLegacyPeriod(String period, List<String> expected) {
        var service = queries(NOW, ZoneOffset.UTC);
        var query = new PracticeRankingQuery("challenge", "basic", null, period, 5);
        var guest = service.getRanking(query);
        var member = service.getRanking(query, 43L);
        assertThat(guest.period()).isEqualTo(period);
        assertThat(guest.items()).extracting(PracticeRankingEntry::nickname).containsExactlyElementsOf(expected);
        assertThat(guest.me()).isNull();
        assertThat(member.items()).isEqualTo(guest.items());
        assertThat(member.me()).isEqualTo(guest.items().getLast());
    }

    private PracticeQueryService queries(Instant now, ZoneId storageZone) {
        return new PracticeQueryService(bests,
                ids -> ids.stream().collect(Collectors.toMap(id -> id, id -> "player-" + id)),
                Clock.fixed(now, storageZone));
    }

    private void result(long userId, String mode, String site, String venue, int round, long ms, String createdAt) {
        jdbc.update("""
                INSERT INTO practice_result (user_id, mode, site_id, venue_id, reached_round, total_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, userId, mode, site, venue, round, ms, LocalDateTime.parse(createdAt));
    }

    private void best(long userId, int round, String updatedAt) {
        jdbc.update("""
                INSERT INTO practice_best (user_id, mode, site_id, reached_round, total_ms, updated_at)
                VALUES (?, 'challenge', 'basic', ?, 500, ?)
                """, userId, round, LocalDateTime.parse(updatedAt));
    }
}
