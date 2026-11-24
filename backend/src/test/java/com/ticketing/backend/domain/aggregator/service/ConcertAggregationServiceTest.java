package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.collector.ConcertSourceCollector;
import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import com.ticketing.backend.domain.aggregator.collector.SourceCollectionException;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties.SourceSettings;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

class ConcertAggregationServiceTest {

    private final ConcertSourceCollector yes24 = collectorFor(ConcertSource.YES24);
    private final ExternalConcertSyncService syncService = mock(ExternalConcertSyncService.class);

    @Test
    @DisplayName("AGG-02 수집기가 없는 출처는 외부 요청 없이 건너뛴다")
    void run_sourceWithoutCollector_skips() {
        ConcertAggregationService service = service(Map.of(
                ConcertSource.NOL_TICKET, enabled(), ConcertSource.YES24, enabled()));

        for (ConcertSource source : List.of(ConcertSource.NOL_TICKET, ConcertSource.INTERPARK)) {
            assertThat(service.run(source))
                    .isEqualTo(AggregationResult.notSynced(source, AggregationOutcome.SKIPPED_NO_COLLECTOR));
        }
        verify(yes24, never()).collect(anyInt());
        verifyNoInteractions(syncService);
    }

    @Test
    @DisplayName("AGG-10 출처 설정이 비활성이거나 없으면 건너뛴다")
    void run_disabledOrMissingSettings_skips() {
        ConcertAggregationService disabled = service(Map.of(
                ConcertSource.YES24, new SourceSettings(false, "-", 3)));
        ConcertAggregationService missing = service(Map.of());

        assertThat(disabled.run(ConcertSource.YES24))
                .isEqualTo(AggregationResult.notSynced(ConcertSource.YES24, AggregationOutcome.SKIPPED_DISABLED));
        assertThat(missing.run(ConcertSource.YES24))
                .isEqualTo(AggregationResult.notSynced(ConcertSource.YES24, AggregationOutcome.SKIPPED_DISABLED));
        verify(yes24, never()).collect(anyInt());
        verifyNoInteractions(syncService);
    }

    @Test
    @DisplayName("AGG-10 사이트 다운·구조 변경 예외는 FAILED이며 DB를 바꾸지 않는다")
    void run_collectionFails_failedWithoutSync() {
        given(yes24.collect(3)).willThrow(new SourceCollectionException("HTTP 503"));

        assertThat(service(Map.of(ConcertSource.YES24, enabled())).run(ConcertSource.YES24))
                .isEqualTo(AggregationResult.notSynced(ConcertSource.YES24, AggregationOutcome.FAILED));
        verifyNoInteractions(syncService);
    }

    @Test
    @DisplayName("AGG-10 수집기의 예상하지 못한 런타임 예외도 해당 출처만 FAILED로 끝낸다")
    void run_unexpectedRuntimeException_failedWithoutSync() {
        given(yes24.collect(3)).willThrow(new NullPointerException("parser bug"));

        assertThat(service(Map.of(ConcertSource.YES24, enabled())).run(ConcertSource.YES24))
                .isEqualTo(AggregationResult.notSynced(ConcertSource.YES24, AggregationOutcome.FAILED));
        verifyNoInteractions(syncService);
    }

    @Test
    @DisplayName("AGG-10 결과 0건은 구조 변경 의심으로 FAILED_EMPTY이며 DB를 바꾸지 않는다")
    void run_emptyResult_failedEmptyWithoutSync() {
        given(yes24.collect(3)).willReturn(List.of());

        assertThat(service(Map.of(ConcertSource.YES24, enabled())).run(ConcertSource.YES24))
                .isEqualTo(AggregationResult.notSynced(ConcertSource.YES24, AggregationOutcome.FAILED_EMPTY));
        verifyNoInteractions(syncService);
    }

    @Test
    @DisplayName("AGG-10 수집 성공 시 설정한 maxPages로 수집하고 동기화 건수를 보고한다")
    void run_success_syncsAndReportsCounts() {
        List<ScrapedConcert> scraped = List.of(scraped("1"), scraped("2"));
        given(yes24.collect(3)).willReturn(scraped);
        given(syncService.sync(ConcertSource.YES24, scraped)).willReturn(new SyncResult(1, 1));

        AggregationResult result = service(Map.of(ConcertSource.YES24, enabled())).run(ConcertSource.YES24);

        assertThat(result).isEqualTo(new AggregationResult(ConcertSource.YES24, AggregationOutcome.SUCCESS, 2, 1, 1));
    }

    @Test
    @DisplayName("AGG-10 한 출처가 실패해도 다른 출처는 정상 수집·동기화한다")
    void run_oneSourceFails_otherSourceStillSucceeds() {
        ConcertSourceCollector melon = collectorFor(ConcertSource.MELON_TICKET);
        given(yes24.collect(3)).willThrow(new SourceCollectionException("HTTP 503"));
        List<ScrapedConcert> melonConcerts = List.of(scraped("9"));
        given(melon.collect(3)).willReturn(melonConcerts);
        given(syncService.sync(ConcertSource.MELON_TICKET, melonConcerts)).willReturn(new SyncResult(1, 0));
        ConcertAggregationService service = new ConcertAggregationService(List.of(yes24, melon), syncService,
                properties(Map.of(ConcertSource.YES24, enabled(), ConcertSource.MELON_TICKET, enabled())));

        assertThat(service.run(ConcertSource.YES24).outcome()).isEqualTo(AggregationOutcome.FAILED);
        assertThat(service.run(ConcertSource.MELON_TICKET))
                .isEqualTo(new AggregationResult(ConcertSource.MELON_TICKET, AggregationOutcome.SUCCESS, 1, 1, 0));
        verify(syncService, never()).sync(org.mockito.ArgumentMatchers.eq(ConcertSource.YES24),
                org.mockito.ArgumentMatchers.anyList());
    }

    @Test
    @DisplayName("AGG-02 같은 출처의 수집기가 둘이면 기동을 막는다")
    void constructor_duplicateCollectors_throwsException() {
        ConcertSourceCollector another = collectorFor(ConcertSource.YES24);

        assertThatThrownBy(() -> new ConcertAggregationService(
                List.of(yes24, another), syncService, properties(Map.of())))
                .isInstanceOf(IllegalStateException.class);
    }

    private ConcertAggregationService service(Map<ConcertSource, SourceSettings> sources) {
        return new ConcertAggregationService(List.of(yes24), syncService, properties(sources));
    }

    private static ConcertAggregatorProperties properties(Map<ConcertSource, SourceSettings> sources) {
        return new ConcertAggregatorProperties(true, "agent", Duration.ofSeconds(10), Duration.ofSeconds(3),
                Duration.ofMinutes(10), sources);
    }

    private static SourceSettings enabled() {
        return new SourceSettings(true, "0 0 */6 * * *", 3);
    }

    private static ConcertSourceCollector collectorFor(ConcertSource source) {
        ConcertSourceCollector collector = mock(ConcertSourceCollector.class);
        given(collector.source()).willReturn(source);
        return collector;
    }

    private static ScrapedConcert scraped(String externalId) {
        return new ScrapedConcert(ConcertSource.YES24, externalId, "제목", null,
                LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 25), null,
                "https://ticket.yes24.com/Perf/" + externalId);
    }
}
