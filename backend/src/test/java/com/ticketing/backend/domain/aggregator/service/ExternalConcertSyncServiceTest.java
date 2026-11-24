package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import com.ticketing.backend.domain.aggregator.repository.ExternalConcertRepository;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.Collection;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyCollection;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class ExternalConcertSyncServiceTest {

    private static final ZoneId SEOUL = ZoneId.of("Asia/Seoul");
    private static final Clock CLOCK = Clock.fixed(Instant.parse("2026-11-24T03:00:00Z"), SEOUL);
    private static final LocalDateTime NOW = LocalDateTime.of(2026, 11, 24, 12, 0);

    @Mock
    private ExternalConcertRepository repository;

    @Test
    @DisplayName("AGG-09 새 외부 ID는 insert한다")
    void sync_newItems_inserted() {
        // given
        given(repository.findBySourceAndExternalIdIn(eq(ConcertSource.YES24), anyCollection())).willReturn(List.of());
        ExternalConcertSyncService service = new ExternalConcertSyncService(repository, CLOCK);

        // when
        SyncResult result = service.sync(ConcertSource.YES24, List.of(scraped("1", "A"), scraped("2", "B")));

        // then
        assertThat(result).isEqualTo(new SyncResult(2, 0));
        List<ExternalConcert> saved = captureSaved();
        assertThat(saved).extracting(ExternalConcert::getExternalId).containsExactly("1", "2");
        assertThat(saved).allSatisfy(concert -> assertThat(concert.getLastSeenAt()).isEqualTo(NOW));
    }

    @Test
    @DisplayName("AGG-09 기존 외부 ID는 갱신하고, 이번 수집에 없는 항목은 삭제하지 않는다")
    void sync_existingItems_updatedWithoutDelete() {
        // given
        ExternalConcert existing = ExternalConcert.create(scraped("1", "옛 제목"), NOW.minusDays(1));
        given(repository.findBySourceAndExternalIdIn(eq(ConcertSource.YES24), anyCollection()))
                .willReturn(List.of(existing));
        ExternalConcertSyncService service = new ExternalConcertSyncService(repository, CLOCK);

        // when
        ScrapedConcert changed = new ScrapedConcert(ConcertSource.YES24, "1", "새 제목", "새 공연장",
                LocalDate.of(2027, 3, 1), LocalDate.of(2027, 3, 2),
                "https://img.example.test/new.jpg", "https://ticket.yes24.com/Perf/1?v=2");
        SyncResult result = service.sync(ConcertSource.YES24, List.of(changed, scraped("2", "B")));

        // then
        assertThat(result).isEqualTo(new SyncResult(1, 1));
        assertThat(existing.getTitle()).isEqualTo("새 제목");
        assertThat(existing.getVenue()).isEqualTo("새 공연장");
        assertThat(existing.getStartDate()).isEqualTo(LocalDate.of(2027, 3, 1));
        assertThat(existing.getEndDate()).isEqualTo(LocalDate.of(2027, 3, 2));
        assertThat(existing.getPosterUrl()).isEqualTo("https://img.example.test/new.jpg");
        assertThat(existing.getDetailUrl()).isEqualTo("https://ticket.yes24.com/Perf/1?v=2");
        assertThat(existing.getLastSeenAt()).isEqualTo(NOW);
        assertThat(captureSaved()).extracting(ExternalConcert::getExternalId).containsExactly("2");
        verify(repository, never()).deleteAll();
        verify(repository, never()).deleteAll(any());
        verify(repository, never()).delete(any());
    }

    @Test
    @DisplayName("AGG-09 같은 배치의 중복 외부 ID는 첫 항목만 쓴다")
    void sync_duplicateIds_firstWins() {
        // given
        given(repository.findBySourceAndExternalIdIn(eq(ConcertSource.YES24), anyCollection())).willReturn(List.of());
        ExternalConcertSyncService service = new ExternalConcertSyncService(repository, CLOCK);

        // when
        SyncResult result = service.sync(ConcertSource.YES24, List.of(scraped("1", "첫째"), scraped("1", "둘째")));

        // then
        assertThat(result).isEqualTo(new SyncResult(1, 0));
        assertThat(captureSaved()).singleElement().extracting(ExternalConcert::getTitle).isEqualTo("첫째");

        @SuppressWarnings("unchecked")
        ArgumentCaptor<Collection<String>> ids = ArgumentCaptor.forClass(Collection.class);
        verify(repository).findBySourceAndExternalIdIn(eq(ConcertSource.YES24), ids.capture());
        assertThat(ids.getValue()).containsExactly("1");
    }

    @Test
    @DisplayName("AGG-09 요청 출처와 다른 항목이 섞이면 저장하지 않는다")
    void sync_mismatchedSource_throwsException() {
        ExternalConcertSyncService service = new ExternalConcertSyncService(repository, CLOCK);
        ScrapedConcert melon = new ScrapedConcert(ConcertSource.MELON_TICKET, "1", "A", null,
                LocalDate.of(2026, 12, 1), LocalDate.of(2026, 12, 1), null, "https://ticket.melon.com/x");

        assertThatThrownBy(() -> service.sync(ConcertSource.YES24, List.of(melon)))
                .isInstanceOf(IllegalArgumentException.class);
        verifyNoInteractions(repository);
    }

    private List<ExternalConcert> captureSaved() {
        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<ExternalConcert>> captor = ArgumentCaptor.forClass(List.class);
        verify(repository).saveAll(captor.capture());
        return captor.getValue();
    }

    private static ScrapedConcert scraped(String externalId, String title) {
        return new ScrapedConcert(ConcertSource.YES24, externalId, title, "공연장",
                LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 26), null,
                "https://ticket.yes24.com/Perf/" + externalId);
    }
}
