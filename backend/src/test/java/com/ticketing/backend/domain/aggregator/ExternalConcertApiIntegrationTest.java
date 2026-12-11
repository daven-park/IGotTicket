package com.ticketing.backend.domain.aggregator;

import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import com.ticketing.backend.domain.aggregator.repository.ExternalConcertRepository;
import com.ticketing.backend.domain.aggregator.service.ExternalConcertSyncService;
import com.ticketing.backend.domain.aggregator.service.SyncResult;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ExternalConcertApiIntegrationTest extends IntegrationTestSupport {

    private static final LocalDateTime SEEN_AT = LocalDateTime.of(2026, 11, 24, 12, 0);

    @Autowired MockMvc mvc;
    @Autowired ExternalConcertRepository repository;
    @Autowired ExternalConcertSyncService syncService;
    @Autowired JdbcTemplate jdbcTemplate;

    @Test
    @DisplayName("AGG-13 인증 없이 전체 목록을 시작일, 같으면 id 오름차순으로 조회한다")
    void list_publicWithoutAuth_sortedByStartDateThenId() throws Exception {
        ExternalConcert later = save(ConcertSource.YES24, "3", LocalDate.of(2027, 2, 1));
        ExternalConcert sameDayFirst = save(ConcertSource.MELON_TICKET, "1", LocalDate.of(2026, 12, 25));
        ExternalConcert sameDaySecond = save(ConcertSource.YES24, "2", LocalDate.of(2026, 12, 25));

        mvc.perform(get("/api/external-concerts"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.totalElements").value(3))
                .andExpect(jsonPath("$.data.size").value(20))
                .andExpect(jsonPath("$.data.content[0].id").value(sameDayFirst.getId()))
                .andExpect(jsonPath("$.data.content[1].id").value(sameDaySecond.getId()))
                .andExpect(jsonPath("$.data.content[2].id").value(later.getId()))
                .andExpect(jsonPath("$.data.content[0].source").value("MELON_TICKET"))
                .andExpect(jsonPath("$.data.content[0].startDate").value("2026-12-25"))
                .andExpect(jsonPath("$.data.content[0].detailUrl").value("https://example.test/1"));
    }

    @Test
    @DisplayName("AGG-13 응답은 저장된 외부 공연의 모든 필드를 담는다")
    void list_responseContainsEveryField() throws Exception {
        LocalDateTime seenAt = LocalDateTime.of(2026, 11, 24, 12, 0, 30);
        ExternalConcert saved = repository.save(ExternalConcert.create(new ScrapedConcert(
                ConcertSource.YES24, "61224", "전체 필드 공연", "테스트 홀",
                LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 27),
                "https://img.example.test/p.jpg", "https://ticket.yes24.com/Perf/61224"), seenAt));

        mvc.perform(get("/api/external-concerts"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.content[0].id").value(saved.getId()))
                .andExpect(jsonPath("$.data.content[0].source").value("YES24"))
                .andExpect(jsonPath("$.data.content[0].externalId").value("61224"))
                .andExpect(jsonPath("$.data.content[0].title").value("전체 필드 공연"))
                .andExpect(jsonPath("$.data.content[0].venue").value("테스트 홀"))
                .andExpect(jsonPath("$.data.content[0].startDate").value("2026-12-25"))
                .andExpect(jsonPath("$.data.content[0].endDate").value("2026-12-27"))
                .andExpect(jsonPath("$.data.content[0].posterUrl").value("https://img.example.test/p.jpg"))
                .andExpect(jsonPath("$.data.content[0].detailUrl").value("https://ticket.yes24.com/Perf/61224"))
                .andExpect(jsonPath("$.data.content[0].lastSeenAt").value("2026-11-24T12:00:30"));
    }

    @Test
    @DisplayName("AGG-13 0이 아닌 페이지는 정렬 순서상 해당 구간의 행을 돌려준다")
    void list_secondPage_returnsNextRowsInOrder() throws Exception {
        save(ConcertSource.YES24, "1", LocalDate.of(2026, 12, 1));
        ExternalConcert second = save(ConcertSource.YES24, "2", LocalDate.of(2026, 12, 2));
        save(ConcertSource.YES24, "3", LocalDate.of(2026, 12, 3));

        mvc.perform(get("/api/external-concerts").param("page", "1").param("size", "1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.page").value(1))
                .andExpect(jsonPath("$.data.size").value(1))
                .andExpect(jsonPath("$.data.totalElements").value(3))
                .andExpect(jsonPath("$.data.totalPages").value(3))
                .andExpect(jsonPath("$.data.content.length()").value(1))
                .andExpect(jsonPath("$.data.content[0].id").value(second.getId()));
    }

    @Test
    @DisplayName("AGG-13 source로 출처를 거른다")
    void list_filterBySource() throws Exception {
        save(ConcertSource.MELON_TICKET, "1", LocalDate.of(2026, 12, 25));
        ExternalConcert yes24 = save(ConcertSource.YES24, "2", LocalDate.of(2026, 12, 26));

        mvc.perform(get("/api/external-concerts").param("source", "YES24"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalElements").value(1))
                .andExpect(jsonPath("$.data.content[0].id").value(yes24.getId()));
    }

    @Test
    @DisplayName("AGG-13 INTERNAL·알 수 없는 출처·범위 밖 size는 400")
    void list_invalidParameters_returns400() throws Exception {
        for (String source : List.of("INTERNAL", "UNKNOWN_SITE")) {
            mvc.perform(get("/api/external-concerts").param("source", source))
                    .andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.success").value(false));
        }
        mvc.perform(get("/api/external-concerts").param("size", "51"))
                .andExpect(status().isBadRequest());
        mvc.perform(get("/api/external-concerts").param("page", "-1"))
                .andExpect(status().isBadRequest());
    }

    @Test
    @DisplayName("AGG-13 숫자가 아니거나 int 범위를 넘는 page/size는 500이 아니라 400")
    void list_malformedOrOverflowPaging_returns400() throws Exception {
        mvc.perform(get("/api/external-concerts").param("page", "2147483648"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.success").value(false));
        mvc.perform(get("/api/external-concerts").param("size", "abc"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.success").value(false));
    }

    @ParameterizedTest
    @CsvSource({
            "not-a-date,", ",2026-02-30", "2026-12-2,", ",''",
            "2026-12-26,2026-12-25"
    })
    @DisplayName("UIR-HOME-06 rejects a malformed or reversed start date range with 400")
    void list_invalidStartDateRange_returns400(String startFrom, String startTo) throws Exception {
        var request = get("/api/external-concerts");
        if (startFrom != null) {
            request.param("startFrom", startFrom);
        }
        if (startTo != null) {
            request.param("startTo", startTo);
        }

        mvc.perform(request)
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.data").value(nullValue()))
                .andExpect(jsonPath("$.message").isNotEmpty());
    }

    @Test
    @DisplayName("UIR-HOME-06 applies date bounds before ordering and paging")
    void list_startDateBounds_filterBeforePaging() throws Exception {
        save(ConcertSource.YES24, "before", LocalDate.of(2026, 12, 24));
        save(ConcertSource.YES24, "first-on-lower-bound", LocalDate.of(2026, 12, 25));
        ExternalConcert second = save(ConcertSource.YES24, "second-on-lower-bound", LocalDate.of(2026, 12, 25));
        save(ConcertSource.MELON_TICKET, "other-source", LocalDate.of(2026, 12, 25));
        ExternalConcert upper = save(ConcertSource.YES24, "upper-bound", LocalDate.of(2026, 12, 26));
        save(ConcertSource.YES24, "after", LocalDate.of(2026, 12, 27));

        mvc.perform(get("/api/external-concerts").param("source", "yes24")
                        .param("startFrom", "2026-12-25").param("startTo", "2026-12-26")
                        .param("page", "1").param("size", "1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalElements").value(3))
                .andExpect(jsonPath("$.data.content[0].id").value(second.getId()));

        mvc.perform(get("/api/external-concerts").param("startFrom", "2026-12-26"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalElements").value(2))
                .andExpect(jsonPath("$.data.content[0].id").value(upper.getId()));

        mvc.perform(get("/api/external-concerts").param("startTo", "2026-12-25"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalElements").value(4));

        mvc.perform(get("/api/external-concerts").param("startFrom", "2026-12-26")
                        .param("startTo", "2026-12-26").param("page", "2147483647"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalElements").value(1))
                .andExpect(jsonPath("$.data.content").isEmpty());
    }

    @Test
    @DisplayName("AGG-09 재동기화는 기존 행을 갱신하고 이번에 없는 행은 남긴다")
    void sync_upsertKeepsMissingRows() {
        SyncResult first = syncService.sync(ConcertSource.YES24, List.of(
                scraped(ConcertSource.YES24, "1", "첫 제목", LocalDate.of(2026, 12, 25)),
                scraped(ConcertSource.YES24, "2", "남는 공연", LocalDate.of(2026, 12, 26))));
        SyncResult second = syncService.sync(ConcertSource.YES24, List.of(
                new ScrapedConcert(ConcertSource.YES24, "1", "바뀐 제목", "바뀐 공연장",
                        LocalDate.of(2027, 3, 1), LocalDate.of(2027, 3, 2),
                        "https://img.example.test/new.jpg", "https://example.test/1?v=2")));

        assertThat(first).isEqualTo(new SyncResult(2, 0));
        assertThat(second).isEqualTo(new SyncResult(0, 1));
        assertThat(repository.findAll()).filteredOn(concert -> concert.getExternalId().equals("1"))
                .singleElement().satisfies(updated -> {
                    assertThat(updated.getVenue()).isEqualTo("바뀐 공연장");
                    assertThat(updated.getStartDate()).isEqualTo(LocalDate.of(2027, 3, 1));
                    assertThat(updated.getEndDate()).isEqualTo(LocalDate.of(2027, 3, 2));
                    assertThat(updated.getPosterUrl()).isEqualTo("https://img.example.test/new.jpg");
                    assertThat(updated.getDetailUrl()).isEqualTo("https://example.test/1?v=2");
                });
        assertThat(repository.findAll())
                .extracting(ExternalConcert::getExternalId, ExternalConcert::getTitle)
                .containsExactlyInAnyOrder(
                        org.assertj.core.groups.Tuple.tuple("1", "바뀐 제목"),
                        org.assertj.core.groups.Tuple.tuple("2", "남는 공연"));
    }

    @Test
    @DisplayName("AGG-01 DB CHECK 제약이 INTERNAL 출처 행을 거부한다")
    void insert_internalSource_rejectedByCheckConstraint() {
        assertThatThrownBy(() -> insertRaw("INTERNAL", "1"))
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    @DisplayName("AGG-09 DB UNIQUE 제약이 같은 출처·외부 ID 중복을 거부한다")
    void insert_duplicateSourceAndExternalId_rejected() {
        insertRaw("YES24", "1");

        assertThatThrownBy(() -> insertRaw("YES24", "1"))
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @org.junit.jupiter.params.ParameterizedTest
    @org.junit.jupiter.params.provider.CsvSource({
            "2147483647,1,,3,3", "2147483647,1,yes24,2,2",
            "1073741824,2,,3,2", "1073741824,2,yes24,2,1"})
    void largeOffsetPreservesMetadata(int page, int size, String source, int total, int pages) throws Exception {
        insertRaw("YES24", "1");
        insertRaw("YES24", "2");
        insertRaw("MELON_TICKET", "3");
        var request = get("/api/external-concerts").param("page", String.valueOf(page))
                .param("size", String.valueOf(size));
        if (source != null) request.param("source", source);
        mvc.perform(request).andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.content").isArray())
                .andExpect(jsonPath("$.data.content.length()").value(0))
                .andExpect(jsonPath("$.data.page").value(page))
                .andExpect(jsonPath("$.data.size").value(size))
                .andExpect(jsonPath("$.data.totalElements").value(total))
                .andExpect(jsonPath("$.data.totalPages").value(pages));
    }

    private void insertRaw(String source, String externalId) {
        jdbcTemplate.update("""
                INSERT INTO external_concerts
                    (source, external_id, title, start_date, end_date, detail_url, last_seen_at, created_at, updated_at)
                VALUES (?, ?, 'title', DATE '2026-12-25', DATE '2026-12-25', 'https://example.test',
                        now(), now(), now())
                """, source, externalId);
    }

    private ExternalConcert save(ConcertSource source, String externalId, LocalDate startDate) {
        return repository.save(ExternalConcert.create(scraped(source, externalId, "제목 " + externalId, startDate), SEEN_AT));
    }

    private static ScrapedConcert scraped(ConcertSource source, String externalId, String title, LocalDate startDate) {
        return new ScrapedConcert(source, externalId, title, "공연장", startDate, startDate, null,
                "https://example.test/" + externalId);
    }
}
