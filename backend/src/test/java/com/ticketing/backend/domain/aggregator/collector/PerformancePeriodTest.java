package com.ticketing.backend.domain.aggregator.collector;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.time.LocalDate;

import static org.assertj.core.api.Assertions.assertThat;

class PerformancePeriodTest {

    @Test
    @DisplayName("AGG-03 하이픈 범위는 시작일과 종료일로 나뉜다")
    void parse_hyphenRange_success() {
        assertThat(PerformancePeriod.parse("2026.12.24 - 2026.12.26"))
                .contains(new PerformancePeriod(LocalDate.of(2026, 12, 24), LocalDate.of(2026, 12, 26)));
    }

    @Test
    @DisplayName("AGG-03 물결 범위는 구분자 주변 공백이 없어도 파싱된다")
    void parse_tildeRangeWithoutSpaces_success() {
        assertThat(PerformancePeriod.parse(" 2026.12.25~2026.12.26 "))
                .contains(new PerformancePeriod(LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 26)));
    }

    @Test
    @DisplayName("AGG-03 단일 날짜는 시작일과 종료일이 같다")
    void parse_singleDate_startEqualsEnd() {
        LocalDate date = LocalDate.of(2027, 1, 3);
        assertThat(PerformancePeriod.parse("2027.01.03")).contains(new PerformancePeriod(date, date));
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(strings = {"", "미정", "2026-12-25", "2026.12.25 ~", "2026.12.25 / 2026.12.26"})
    @DisplayName("AGG-03 형식이 다르면 empty")
    void parse_invalidFormat_empty(String text) {
        assertThat(PerformancePeriod.parse(text)).isEmpty();
    }

    @Test
    @DisplayName("AGG-03 존재하지 않는 날짜는 empty")
    void parse_nonexistentDate_empty() {
        assertThat(PerformancePeriod.parse("2026.02.30")).isEmpty();
    }

    @Test
    @DisplayName("AGG-03 종료일이 시작일보다 앞서면 empty")
    void parse_reversedRange_empty() {
        assertThat(PerformancePeriod.parse("2026.12.26 - 2026.12.24")).isEmpty();
    }
}
