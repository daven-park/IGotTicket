package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MelonTicketParserTest {

    private final MelonTicketParser parser = new MelonTicketParser();

    @Test
    @DisplayName("AGG-04 목록 JSON을 수집 필드로 매핑하고 불량 항목은 건너뛴다")
    void parse_fixture_mapsValidItemsAndSkipsInvalid() throws IOException {
        List<ScrapedConcert> result = parser.parse(fixture("aggregator/melon-prod-list.json"));

        assertThat(result).containsExactly(
                new ScrapedConcert(ConcertSource.MELON_TICKET, "900001", "테스트 콘서트 A", "테스트 홀",
                        LocalDate.of(2026, 12, 24), LocalDate.of(2026, 12, 26),
                        "https://cdnticket.melon.co.kr/resource/image/upload/product/2026/11/test-a.jpg",
                        "https://ticket.melon.com/performance/index.htm?prodId=900001"),
                new ScrapedConcert(ConcertSource.MELON_TICKET, "900002", "단일 날짜 공연", null,
                        LocalDate.of(2027, 1, 3), LocalDate.of(2027, 1, 3),
                        "https://cdn.example.test/test-b.jpg",
                        "https://ticket.melon.com/performance/index.htm?prodId=900002"));
    }

    @Test
    @DisplayName("AGG-04 포스터 필드가 없으면 posterUrl은 null")
    void parse_missingPoster_null() {
        String json = """
                {"result":0,"data":[{"prodId":1,"title":"제목","periodInfo":"2027.01.03"}]}
                """;

        assertThat(parser.parse(json)).singleElement()
                .extracting(ScrapedConcert::posterUrl).isNull();
    }

    @Test
    @DisplayName("AGG-04 ID·포스터 경로의 앞뒤 공백은 URL을 만들기 전에 제거한다")
    void parse_whitespaceAroundIdAndPoster_normalizedBeforeUrl() {
        String json = """
                {"result":0,"data":[{"prodId":" 77 ","title":"제목","periodInfo":"2027.01.03",
                 "posterImg":"  /p.jpg ","placeName":""}]}
                """;

        assertThat(parser.parse(json)).containsExactly(new ScrapedConcert(
                ConcertSource.MELON_TICKET, "77", "제목", null,
                LocalDate.of(2027, 1, 3), LocalDate.of(2027, 1, 3),
                "https://cdnticket.melon.co.kr/p.jpg",
                "https://ticket.melon.com/performance/index.htm?prodId=77"));
    }

    @Test
    @DisplayName("AGG-04 data가 빈 배열이면 빈 목록")
    void parse_emptyData_returnsEmpty() {
        assertThat(parser.parse("{\"result\":0,\"data\":[]}")).isEmpty();
    }

    @Test
    @DisplayName("AGG-04 result가 0이 아니면 구조 오류")
    void parse_resultNotZero_throwsException() {
        assertThatThrownBy(() -> parser.parse("{\"result\":-1,\"data\":[]}"))
                .isInstanceOf(SourceCollectionException.class);
    }

    @Test
    @DisplayName("AGG-04 result가 없으면 구조 오류")
    void parse_missingResult_throwsException() {
        assertThatThrownBy(() -> parser.parse("{\"data\":[]}"))
                .isInstanceOf(SourceCollectionException.class);
    }

    @Test
    @DisplayName("AGG-04 data가 배열이 아니면 구조 오류")
    void parse_dataNotArray_throwsException() {
        assertThatThrownBy(() -> parser.parse("{\"result\":0,\"data\":{}}"))
                .isInstanceOf(SourceCollectionException.class);
        assertThatThrownBy(() -> parser.parse("{\"result\":0}"))
                .isInstanceOf(SourceCollectionException.class);
    }

    @Test
    @DisplayName("AGG-04 JSON이 아니면 구조 오류이며 본문을 메시지에 넣지 않는다")
    void parse_notJson_throwsWithoutBody() {
        String body = "<html>secret-body</html>";

        assertThatThrownBy(() -> parser.parse(body))
                .isInstanceOf(SourceCollectionException.class)
                .message().doesNotContain("secret-body");
    }

    static String fixture(String path) throws IOException {
        return new ClassPathResource(path).getContentAsString(StandardCharsets.UTF_8);
    }
}
