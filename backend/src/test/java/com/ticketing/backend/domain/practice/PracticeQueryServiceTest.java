package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.repository.UserRepository;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.ZoneId;
import java.util.List;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
@DisplayName("PRAC-15/16 조회 서비스")
class PracticeQueryServiceTest {
    @Mock PracticeBestRepository bests;
    @Mock UserRepository users;
    private final Instant now = Instant.parse("2026-11-24T01:23:45Z");

    private PracticeQueryService service() {
        return new PracticeQueryService(bests, users, Clock.fixed(now, ZoneOffset.UTC));
    }

    @Test
    @DisplayName("내 기록 키는 모드·사이트·공연장이고 null은 all이다")
    void recordsKeyMapping() {
        when(bests.findAllByUserId(42L)).thenReturn(List.of(
                best(42L, "practice", "basic", "kspo-dome", 2, 3000),
                best(42L, "challenge", "nol", null, 4, 8000)));
        var records = service().getMyRecords(42L);
        assertThat(records.keySet()).containsExactlyInAnyOrder("practice:basic:kspo-dome", "challenge:nol:all");
        assertThat(records.get("practice:basic:kspo-dome").round()).isEqualTo(2);
        assertThat(records.get("challenge:nol:all").totalMs()).isEqualTo(8000L);
        verifyNoInteractions(users);
    }

    @Test
    @DisplayName("순위 순서를 보존하며 사용자 표시명만 일괄 읽고 누락 사용자는 대체 표시한다")
    void rankingNamesAndOrder() {
        when(bests.findRanking("practice", "basic", "kspo-dome", null, 10)).thenReturn(List.of(
                best(43L, "practice", "basic", "kspo-dome", 5, 9000),
                best(42L, "practice", "basic", "kspo-dome", 4, 1000)));
        var user = User.builder().name("현재 표시명").email("practice@example.test").password("unused").build();
        ReflectionTestUtils.setField(user, "id", 43L);
        when(users.findAllById(List.of(43L, 42L))).thenReturn(List.of(user));
        var ranking = service().getRanking(new PracticeRankingQuery("practice", "basic", "kspo-dome", "ALL", 10));
        assertThat(ranking.generatedAt()).isEqualTo(now);
        assertThat(ranking.items()).extracting(entry -> entry.rank()).containsExactly(1, 2);
        assertThat(ranking.items()).extracting(entry -> entry.nickname()).containsExactly("현재 표시명", "탈퇴한 사용자");
        assertThat(ranking.items()).extracting(entry -> entry.reachedRound()).containsExactly(5, 4);
        verify(users).findAllById(List.of(43L, 42L));
        verifyNoMoreInteractions(users);
    }

    @Test
    @DisplayName("DAILY와 WEEKLY는 UTC 당일·월요일 시작 시각을 사용한다")
    void utcPeriodCutoffs() {
        when(bests.findRanking(anyString(), anyString(), isNull(), any(), eq(10))).thenReturn(List.of());
        var service = service();
        assertThat(service.getRanking(new PracticeRankingQuery("challenge", "basic", null, "DAILY", 10)).items()).isEmpty();
        service.getRanking(new PracticeRankingQuery("challenge", "basic", null, "WEEKLY", 10));
        verify(bests).findRanking("challenge", "basic", null, LocalDateTime.of(2026, 11, 24, 0, 0), 10);
        verify(bests).findRanking("challenge", "basic", null, LocalDateTime.of(2026, 11, 23, 0, 0), 10);
        verifyNoInteractions(users);
    }

    @Test
    @DisplayName("UTC 기간 경계를 기존 엔티티 타임스탬프 저장 시간대로 변환한다")
    void periodBoundaryUsesStorageZone() {
        when(bests.findRanking(anyString(), anyString(), isNull(), any(), eq(10))).thenReturn(List.of());
        var service = new PracticeQueryService(bests, users, Clock.fixed(now, ZoneId.of("Asia/Seoul")));
        service.getRanking(new PracticeRankingQuery("challenge", "basic", null, "DAILY", 10));
        verify(bests).findRanking("challenge", "basic", null, LocalDateTime.of(2026, 11, 24, 9, 0), 10);
    }

    private PracticeBest best(Long userId, String mode, String site, String venue, int round, long time) {
        return PracticeBest.builder().userId(userId).mode(mode).siteId(site).venueId(venue).reachedRound(round).totalMs(time).build();
    }
}
