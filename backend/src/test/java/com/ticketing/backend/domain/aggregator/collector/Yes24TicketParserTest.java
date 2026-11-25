package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.time.LocalDate;

import static com.ticketing.backend.domain.aggregator.collector.MelonTicketParserTest.fixture;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class Yes24TicketParserTest {

    private static final String TOTAL_MARKER = "<input type='hidden' id='ListTotalCnt' value='%d' />";

    private final Yes24TicketParser parser = new Yes24TicketParser();

    @Test
    @DisplayName("AGG-05 목록 fragment를 수집 필드로 매핑하고 불량 항목은 건너뛴다")
    void parse_fixture_mapsValidItemsAndSkipsInvalid() throws IOException {
        Yes24TicketParser.Yes24Page page = parser.parse(fixture("aggregator/yes24-genre-list.html"));

        assertThat(page.concerts()).containsExactly(
                new ScrapedConcert(ConcertSource.YES24, "70001", "테스트 투어 in 대구", "테스트 컨벤션홀",
                        LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 26),
                        "https://tkfile.example.test/upload2/PerfBlog/70001.jpg/dims/quality/70/",
                        "https://ticket.yes24.com/Perf/70001"),
                new ScrapedConcert(ConcertSource.YES24, "70002", "포스터 없는 공연", null,
                        LocalDate.of(2027, 1, 3), LocalDate.of(2027, 1, 3),
                        null,
                        "https://ticket.yes24.com/Perf/70002"),
                new ScrapedConcert(ConcertSource.YES24, "70006", "절대 경로 포스터", "테스트 아레나",
                        LocalDate.of(2027, 2, 1), LocalDate.of(2027, 2, 2),
                        "https://tkfile.example.test/70006.jpg",
                        "https://ticket.yes24.com/Perf/70006"));
    }

    @Test
    @DisplayName("AGG-05 원본 항목 수는 불량 항목까지 세고, 전체 건수는 ListTotalCnt에서 읽는다")
    void parse_fixture_reportsListingAndTotalCounts() throws IOException {
        Yes24TicketParser.Yes24Page page = parser.parse(fixture("aggregator/yes24-genre-list.html"));

        assertThat(page.listingCount()).isEqualTo(6);
        assertThat(page.totalCount()).isEqualTo(6);
    }

    @Test
    @DisplayName("AGG-05 항목이 없는 페이지는 빈 목록과 원본 항목 0개")
    void parse_emptyPage_returnsEmpty() throws IOException {
        Yes24TicketParser.Yes24Page page = parser.parse(fixture("aggregator/yes24-empty-page.html"));

        assertThat(page.concerts()).isEmpty();
        assertThat(page.listingCount()).isZero();
        assertThat(page.totalCount()).isEqualTo(179);
    }

    @Test
    @DisplayName("AGG-05 기간 문단이 없는 항목은 건너뛰지만 원본 항목으로는 센다")
    void parse_missingPeriodParagraph_skipped() {
        Yes24TicketParser.Yes24Page page = parser.parse(
                withTotal(1, "<a onclick='jsf_base_GoToPerfDetail(1);'><p class='list-b-tit1'>제목</p></a>"));

        assertThat(page.concerts()).isEmpty();
        assertThat(page.listingCount()).isEqualTo(1);
    }

    @Test
    @DisplayName("AGG-05 제목 문단이 없는 항목은 건너뛴다")
    void parse_missingTitleParagraph_skipped() {
        String html = withTotal(1, "<a onclick='jsf_base_GoToPerfDetail(1);'><p class='list-b-tit2'>2027.01.03</p></a>");

        assertThat(parser.parse(html).concerts()).isEmpty();
    }

    @Test
    @DisplayName("AGG-05 포스터 경로의 앞뒤 공백은 https 접두 전에 제거한다")
    void parse_whitespaceAroundPoster_normalizedBeforePrefix() {
        String html = withTotal(1, "<a onclick='jsf_base_GoToPerfDetail(5);'>"
                + "<img data-src='  //tk.example.test/a.jpg ' />"
                + "<p class='list-b-tit1'>제목</p><p class='list-b-tit2'>2027.01.03</p></a>");

        assertThat(parser.parse(html).concerts()).singleElement()
                .extracting(ScrapedConcert::posterUrl).isEqualTo("https://tk.example.test/a.jpg");
    }

    @Test
    @DisplayName("AGG-05 ListTotalCnt가 없으면 구조 변경으로 본다")
    void parse_missingTotalCount_throwsException() {
        assertThatThrownBy(() -> parser.parse("<html><body>점검 중</body></html>"))
                .isInstanceOf(SourceCollectionException.class);
    }

    @Test
    @DisplayName("AGG-05 ListTotalCnt가 숫자가 아니면 구조 변경으로 본다")
    void parse_nonNumericTotalCount_throwsException() {
        assertThatThrownBy(() -> parser.parse("<input type='hidden' id='ListTotalCnt' value='many' />"))
                .isInstanceOf(SourceCollectionException.class);
    }

    static String withTotal(int total, String listings) {
        return listings + TOTAL_MARKER.formatted(total);
    }
}
