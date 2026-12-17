package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import com.ticketing.backend.domain.aggregator.dto.ExternalConcertPageResponse;
import com.ticketing.backend.domain.aggregator.dto.ExternalConcertResponse;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import com.ticketing.backend.domain.aggregator.repository.ExternalConcertRepository;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.hamcrest.Matchers.nullValue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(MockitoExtension.class)
class ExternalConcertQueryServiceTest {

    @Mock
    private ExternalConcertRepository repository;

    @InjectMocks
    private ExternalConcertQueryService service;

    @Test
    @DisplayName("AGG-13 출처를 생략하면 전체를 시작일·id 오름차순으로 조회한다")
    void getConcerts_noSource_findAllSorted() {
        // given
        ExternalConcert concert = ExternalConcert.create(scraped(), LocalDateTime.of(2026, 11, 24, 12, 0));
        given(repository.findAll(any(Pageable.class))).willReturn(new PageImpl<>(List.of(concert)));

        // when
        ExternalConcertPageResponse result = service.getConcerts(null, 0, 20);

        // then
        assertThat(result.content()).singleElement().satisfies(response -> {
            assertThat(response.source()).isEqualTo("YES24");
            assertThat(response.externalId()).isEqualTo("61224");
            assertThat(response.detailUrl()).isEqualTo("https://ticket.yes24.com/Perf/61224");
        });
        ArgumentCaptor<Pageable> pageable = ArgumentCaptor.forClass(Pageable.class);
        verify(repository).findAll(pageable.capture());
        assertThat(pageable.getValue().getPageSize()).isEqualTo(20);
        assertThat(pageable.getValue().getSort())
                .isEqualTo(Sort.by(Sort.Order.asc("startDate"), Sort.Order.asc("id")));
    }

    @Test
    @DisplayName("AGG-13 빈 출처 문자열은 전체 조회로 본다")
    void getConcerts_blankSource_findAll() {
        given(repository.findAll(any(Pageable.class))).willReturn(Page.empty());

        assertThat(service.getConcerts("  ", 1, 10).content()).isEmpty();
        verify(repository).findAll(any(Pageable.class));
    }

    @Test
    @DisplayName("AGG-13 출처를 지정하면 공백·대소문자를 정규화해 해당 출처만 조회한다")
    void getConcerts_withSource_filtersBySource() {
        given(repository.findBySource(eq(ConcertSource.MELON_TICKET), any(Pageable.class))).willReturn(Page.empty());

        service.getConcerts(" melon_ticket ", 0, 50);

        verify(repository).findBySource(eq(ConcertSource.MELON_TICKET), any(Pageable.class));
    }

    @Test
    @DisplayName("UIR-HOME-06 filters by an inclusive start date range")
    void getConcerts_withStartDateRange_includesBothBounds() {
        // given
        LocalDate startFrom = LocalDate.of(2026, 12, 25);
        LocalDate startTo = LocalDate.of(2026, 12, 26);
        LocalDateTime seenAt = LocalDateTime.of(2026, 11, 24, 12, 0);
        ExternalConcert first = ExternalConcert.create(scraped(), seenAt);
        ExternalConcert last = ExternalConcert.create(new ScrapedConcert(ConcertSource.YES24, "61225",
                "제목", "공연장", startTo, startTo, null, "https://ticket.yes24.com/Perf/61225"), seenAt);
        given(repository.findWindow("YES24", startFrom, startTo, 0, 20))
                .willReturn(List.of(first, last));
        given(repository.countWindow("YES24", startFrom, startTo)).willReturn(2L);

        // when
        ExternalConcertPageResponse result =
                service.getConcerts("yes24", 0, 20, "2026-12-25", "2026-12-26");

        // then
        assertThat(result.content()).extracting(ExternalConcertResponse::startDate)
                .containsExactly(startFrom, startTo);
        assertThat(result.totalElements()).isEqualTo(2);
    }

    @ParameterizedTest
    @ValueSource(strings = {"INTERNAL", "UNKNOWN_SITE"})
    @DisplayName("AGG-13 INTERNAL이나 알 수 없는 출처는 400(IllegalArgumentException)")
    void getConcerts_unsupportedSource_throwsException(String source) {
        assertThatThrownBy(() -> service.getConcerts(source, 0, 20))
                .isInstanceOf(IllegalArgumentException.class);
        verifyNoInteractions(repository);
    }

    @ParameterizedTest
    @CsvSource({"-1,20", "0,0", "0,51"})
    @DisplayName("AGG-13 page는 0 이상, size는 1~50")
    void getConcerts_pageOrSizeOutOfRange_throwsException(int page, int size) {
        assertThatThrownBy(() -> service.getConcerts(null, page, size))
                .isInstanceOf(IllegalArgumentException.class);
        verifyNoInteractions(repository);
    }

    @Nested
    class LastSeenBySource extends IntegrationTestSupport {
        private static final Clock CLOCK = Clock.fixed(Instant.parse("2026-12-15T09:00:30Z"), ZoneOffset.UTC);
        private static final LocalDateTime LATEST = LocalDateTime.now(CLOCK);

        @Autowired
        private ExternalConcertRepository storedConcerts;

        @Autowired
        private MockMvc mvc;

        @Test
        @DisplayName("UIR-MK-28 reports the latest seen time per source independent of page and date filters")
        void reportsLatestSeenIndependentlyOfFilters() throws Exception {
            store(ConcertSource.YES24, "outside-date-range", LocalDate.of(2026, 12, 26), LATEST);
            store(ConcertSource.YES24, "first", LocalDate.of(2026, 12, 24), LATEST.minusDays(3));
            store(ConcertSource.YES24, "second", LocalDate.of(2026, 12, 25), LATEST.minusDays(2));
            store(ConcertSource.MELON_TICKET, "melon", LocalDate.of(2026, 12, 27), LATEST.minusDays(1));

            assertLatestTimes(get("/api/external-concerts").param("size", "1"))
                    .andExpect(jsonPath("$.data.content[0].externalId").value("first"));
            assertLatestTimes(get("/api/external-concerts")
                    .param("source", "YES24").param("startTo", "2026-12-25")
                    .param("page", "1").param("size", "1"))
                    .andExpect(jsonPath("$.data.content[0].externalId").value("second"));
            assertLatestTimes(get("/api/external-concerts")
                    .param("source", "YES24").param("startFrom", "2027-01-01"))
                    .andExpect(jsonPath("$.data.content").isEmpty());
            assertLatestTimes(get("/api/external-concerts").param("source", "YES24").param("page", "9"))
                    .andExpect(jsonPath("$.data.content").isEmpty());
        }

        @Test
        @DisplayName("UIR-MK-28 returns null for a source without stored concerts")
        void returnsNullForEachSourceWithoutStoredConcerts() throws Exception {
            store(ConcertSource.YES24, "yes24", LocalDate.of(2026, 12, 25), LATEST);

            mvc.perform(get("/api/external-concerts").param("source", "NOL_TICKET"))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.content").isEmpty())
                    .andExpect(jsonPath("$.data.lastSeenBySource.YES24").value(LATEST.toString()))
                    .andExpect(jsonPath("$.data.lastSeenBySource.MELON_TICKET").value(nullValue()))
                    .andExpect(jsonPath("$.data.lastSeenBySource.NOL_TICKET").value(nullValue()))
                    .andExpect(jsonPath("$.data.lastSeenBySource.INTERPARK").value(nullValue()))
                    .andExpect(jsonPath("$.data.lastSeenBySource.INTERNAL").doesNotHaveJsonPath());
        }

        private ResultActions assertLatestTimes(MockHttpServletRequestBuilder request) throws Exception {
            return mvc.perform(request)
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.lastSeenBySource.YES24").value(LATEST.toString()))
                    .andExpect(jsonPath("$.data.lastSeenBySource.MELON_TICKET").value(LATEST.minusDays(1).toString()));
        }

        private void store(ConcertSource source, String id, LocalDate startDate, LocalDateTime seenAt) {
            storedConcerts.save(ExternalConcert.create(new ScrapedConcert(source, id, "공연", "공연장",
                    startDate, startDate, null, "https://example.test/" + id), seenAt));
        }
    }

    private static ScrapedConcert scraped() {
        return new ScrapedConcert(ConcertSource.YES24, "61224", "제목", "공연장",
                LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 26), null,
                "https://ticket.yes24.com/Perf/61224");
    }
}
