package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.time.LocalDate;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;

class ScrapedConcertTest {

    private static final String PERIOD = "2026.12.24 - 2026.12.26";
    private static final String DETAIL = "https://ticket.yes24.com/Perf/1";

    @Test
    @DisplayName("AGG-03b 문자열은 공백을 제거하고 빈 선택값은 null로 정규화한다")
    void of_trimsAndBlankOptionalBecomesNull() {
        Optional<ScrapedConcert> result = ScrapedConcert.of(
                ConcertSource.YES24, " 1 ", "  제목  ", "   ", PERIOD, " ", DETAIL);

        assertThat(result).contains(new ScrapedConcert(
                ConcertSource.YES24, "1", "제목", null,
                LocalDate.of(2026, 12, 24), LocalDate.of(2026, 12, 26), null, DETAIL));
    }

    @Test
    @DisplayName("AGG-03b 외부 ID가 비면 empty")
    void of_blankExternalId_empty() {
        assertThat(ScrapedConcert.of(ConcertSource.YES24, " ", "제목", null, PERIOD, null, DETAIL)).isEmpty();
        assertThat(ScrapedConcert.of(ConcertSource.YES24, null, "제목", null, PERIOD, null, DETAIL)).isEmpty();
    }

    @Test
    @DisplayName("AGG-03b 제목이 비면 empty")
    void of_blankTitle_empty() {
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", " ", null, PERIOD, null, DETAIL)).isEmpty();
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(strings = {"", "   "})
    @DisplayName("AGG-03b 필수값 detailUrl이 없거나 비면 empty")
    void of_missingDetailUrl_empty(String detailUrl) {
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", "제목", null, PERIOD, null, detailUrl)).isEmpty();
    }

    @Test
    @DisplayName("AGG-03b 기간을 해석할 수 없으면 empty")
    void of_invalidPeriod_empty() {
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", "제목", null, "미정", null, DETAIL)).isEmpty();
    }

    @Test
    @DisplayName("AGG-03b 각 필드의 최대 길이는 허용하고 초과하면 empty")
    void of_lengthLimits() {
        assertThat(ScrapedConcert.of(ConcertSource.YES24, repeat(50), repeat(300), repeat(200), PERIOD,
                repeat(500), repeat(500))).isPresent();

        assertThat(ScrapedConcert.of(ConcertSource.YES24, repeat(51), "제목", null, PERIOD, null, DETAIL)).isEmpty();
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", repeat(301), null, PERIOD, null, DETAIL)).isEmpty();
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", "제목", repeat(201), PERIOD, null, DETAIL)).isEmpty();
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", "제목", null, PERIOD, repeat(501), DETAIL)).isEmpty();
        assertThat(ScrapedConcert.of(ConcertSource.YES24, "1", "제목", null, PERIOD, null, repeat(501))).isEmpty();
    }

    private static String repeat(int length) {
        return "a".repeat(length);
    }
}
