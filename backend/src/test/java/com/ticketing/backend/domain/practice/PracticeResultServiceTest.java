package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.entity.PracticeResult;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.repository.PracticeResultRepository;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.domain.practice.service.PracticeSubmissionLimitException;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.annotation.Autowired;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
@DisplayName("PRAC-BE-01 결과 제출 서비스")
class PracticeResultServiceTest {
    @Mock PracticeResultRepository results;
    @Mock PracticeBestRepository bests;
    @Mock PointsService points;
    @InjectMocks PracticeService service;

    @Test
    @DisplayName("첫 제출은 인증 사용자 결과와 최고 기록을 모두 저장한다")
    void firstResultCreatesBest() {
        var request = request(1, 1000L);
        when(bests.findByUserIdAndModeAndSiteIdAndVenueId(42L, "practice", "basic", "kspo-dome"))
                .thenReturn(Optional.empty());
        when(results.save(any())).thenAnswer(invocation -> invocation.getArgument(0));
        assertThat(service.submit(42L, request).bestUpdated()).isTrue();
        var captured = ArgumentCaptor.forClass(PracticeResult.class);
        verify(results).save(captured.capture());
        assertThat(captured.getValue().getUserId()).isEqualTo(42L);
        assertThat(captured.getValue().getReachedRound()).isEqualTo(1);
        assertThat(captured.getValue().getTotalMs()).isEqualTo(1000L);
        verify(bests).save(argThat(best -> best.getUserId().equals(42L) && best.getReachedRound() == 1));
        var ordered = inOrder(bests, results);
        ordered.verify(bests).lockUser(42L);
        ordered.verify(results).countByUserIdAndCreatedAtGreaterThanEqual(eq(42L), any(LocalDateTime.class));
        ordered.verify(results).save(any());
    }

    @ParameterizedTest
    @CsvSource({"4,90000,true", "3,29999,true", "3,30000,false", "3,30001,false", "2,1,false"})
    @DisplayName("라운드 우선·동률 시간순 비교이며 모든 유효 결과는 보존한다")
    void updatesOnlyBetter(int round, long time, boolean improved) {
        var best = PracticeBest.builder().userId(42L).mode("practice").siteId("basic").venueId("kspo-dome")
                .reachedRound(3).totalMs(30000L).build();
        when(bests.findByUserIdAndModeAndSiteIdAndVenueId(42L, "practice", "basic", "kspo-dome"))
                .thenReturn(Optional.of(best));
        when(results.save(any())).thenAnswer(invocation -> invocation.getArgument(0));
        assertThat(service.submit(42L, request(round, time)).bestUpdated()).isEqualTo(improved);
        assertThat(best.getReachedRound()).isEqualTo(improved ? round : 3);
        assertThat(best.getTotalMs()).isEqualTo(improved ? time : 30000L);
        verify(results).save(any());
        verify(bests, never()).save(any());
    }

    @Test
    @DisplayName("챌린지는 null 공연장 키로 조회·저장한다")
    void challengeHasNullVenue() {
        var saved = mock(PracticeResult.class);
        var request = new PracticeResultRequest("challenge", "nol", null, 1, 1000L);
        when(results.save(any())).thenReturn(saved);
        when(points.recordChallenge(42L, saved, request, true)).thenReturn(new PracticeResultResponse(7L, true, 10));
        assertThat(service.submit(42L, request).pointsGranted()).isEqualTo(10);
        verify(bests).findByUserIdAndModeAndSiteIdAndVenueId(42L, "challenge", "nol", null);
        verify(bests).save(argThat(best -> best.getVenueId() == null && best.getMode().equals("challenge")));
    }

    @Test
    @DisplayName("사용자별 최근 제출 10개면 저장 전에 제한한다")
    void rateLimitRejectsBeforeWrites() {
        when(results.countByUserIdAndCreatedAtGreaterThanEqual(eq(42L), any())).thenReturn(10L);
        assertThatThrownBy(() -> service.submit(42L, request(1, 1L))).isInstanceOf(PracticeSubmissionLimitException.class);
        verify(bests).lockUser(42L);
        verify(results, never()).save(any());
        verify(bests, never()).save(any());
    }

    @Test
    @DisplayName("GCTX-02 replaysExistingChallengeWithoutWriting")
    void replaysExistingChallengeWithoutWriting() {
        var request = new PracticeResultRequest("challenge", "basic", null, 2, 1500L, UUID.randomUUID().toString());
        var previous = new PracticeResultResponse(51L, true, null, "PENDING");
        when(points.existingChallenge(42L, request)).thenReturn(Optional.of(previous));
        assertThat(service.submit(42L, request)).isEqualTo(previous);
        verify(bests).lockUser(42L);
        verifyNoInteractions(results);
        verify(bests, never()).save(any());
    }

    @Nested
    class QuickClickPersistence extends PracticePostgresTestSupport {
        @Autowired PracticeService submissions;
        @Autowired PracticeResultRepository storedResults;
        @Autowired PracticeBestRepository storedBests;
        @Autowired EntityManager entityManager;

        @Test
        @DisplayName("UIR-CLICK-04 accepts a quick-click record and keeps the fastest as best")
        void acceptsQuickClickAndKeepsFastest() {
            long userId = 42L;
            var first = submissions.submit(userId, new PracticeResultRequest("quick-click", "basic", null, 0, 3512L));
            var faster = submissions.submit(userId, new PracticeResultRequest("quick-click", "basic", null, 0, 2100L));
            var slower = submissions.submit(userId, new PracticeResultRequest("quick-click", "basic", null, 0, 4000L));
            assertThat(first.bestUpdated()).isTrue();
            assertThat(faster.bestUpdated()).isTrue();
            assertThat(slower.bestUpdated()).isFalse();

            entityManager.flush();
            entityManager.clear();
            assertThat(storedResults.findAllById(List.of(first.id(), faster.id(), slower.id())))
                    .extracting(PracticeResult::getTotalMs).containsExactlyInAnyOrder(3512L, 2100L, 4000L);
            assertThat(storedBests.findByUserIdAndModeAndSiteIdAndVenueId(userId, "quick-click", "basic", null))
                    .hasValueSatisfying(best -> {
                        assertThat(best.getReachedRound()).isZero();
                        assertThat(best.getTotalMs()).isEqualTo(2100L);
                    });
        }
    }

    private PracticeResultRequest request(int round, long time) {
        return new PracticeResultRequest("practice", "basic", "kspo-dome", round, time);
    }
}
