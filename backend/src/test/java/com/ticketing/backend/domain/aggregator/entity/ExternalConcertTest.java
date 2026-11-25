package com.ticketing.backend.domain.aggregator.entity;

import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;
import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ExternalConcertTest {

    private static final LocalDateTime SEEN_AT = LocalDateTime.of(2026, 11, 24, 12, 0);

    @Test
    @DisplayName("AGG-01 INTERNAL 출처로는 외부 공연을 만들 수 없다")
    void create_internalSource_throwsException() {
        assertThatThrownBy(() -> ExternalConcert.create(scraped(ConcertSource.INTERNAL, "1", "제목"), SEEN_AT))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    @DisplayName("AGG-01 수집 결과의 모든 필드와 확인 시각을 복사한다")
    void create_copiesAllFields() {
        ExternalConcert concert = ExternalConcert.create(scraped(ConcertSource.YES24, "61224", "제목"), SEEN_AT);

        assertThat(concert.getSource()).isEqualTo(ConcertSource.YES24);
        assertThat(concert.getExternalId()).isEqualTo("61224");
        assertThat(concert.getTitle()).isEqualTo("제목");
        assertThat(concert.getVenue()).isEqualTo("공연장");
        assertThat(concert.getStartDate()).isEqualTo(LocalDate.of(2026, 12, 25));
        assertThat(concert.getEndDate()).isEqualTo(LocalDate.of(2026, 12, 26));
        assertThat(concert.getPosterUrl()).isEqualTo("https://img.example.test/p.jpg");
        assertThat(concert.getDetailUrl()).isEqualTo("https://ticket.yes24.com/Perf/61224");
        assertThat(concert.getLastSeenAt()).isEqualTo(SEEN_AT);
    }

    @Test
    @DisplayName("AGG-09 같은 출처·외부 ID의 재수집은 모든 변경 가능 필드와 확인 시각을 갱신한다")
    void refresh_sameIdentity_updatesAllMutableFields() {
        ExternalConcert concert = ExternalConcert.create(scraped(ConcertSource.YES24, "61224", "옛 제목"), SEEN_AT);
        LocalDateTime later = SEEN_AT.plusHours(6);
        ScrapedConcert changed = new ScrapedConcert(ConcertSource.YES24, "61224", "새 제목", "새 공연장",
                LocalDate.of(2027, 3, 1), LocalDate.of(2027, 3, 2),
                "https://img.example.test/new.jpg", "https://ticket.yes24.com/Perf/61224?v=2");

        concert.refresh(changed, later);

        assertThat(concert.getTitle()).isEqualTo("새 제목");
        assertThat(concert.getVenue()).isEqualTo("새 공연장");
        assertThat(concert.getStartDate()).isEqualTo(LocalDate.of(2027, 3, 1));
        assertThat(concert.getEndDate()).isEqualTo(LocalDate.of(2027, 3, 2));
        assertThat(concert.getPosterUrl()).isEqualTo("https://img.example.test/new.jpg");
        assertThat(concert.getDetailUrl()).isEqualTo("https://ticket.yes24.com/Perf/61224?v=2");
        assertThat(concert.getLastSeenAt()).isEqualTo(later);
    }

    @Test
    @DisplayName("AGG-09 다른 출처나 외부 ID로는 갱신할 수 없다")
    void refresh_differentIdentity_throwsException() {
        ExternalConcert concert = ExternalConcert.create(scraped(ConcertSource.YES24, "61224", "제목"), SEEN_AT);

        assertThatThrownBy(() -> concert.refresh(scraped(ConcertSource.MELON_TICKET, "61224", "제목"), SEEN_AT))
                .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> concert.refresh(scraped(ConcertSource.YES24, "99999", "제목"), SEEN_AT))
                .isInstanceOf(IllegalArgumentException.class);
    }

    private static ScrapedConcert scraped(ConcertSource source, String externalId, String title) {
        return new ScrapedConcert(source, externalId, title, "공연장",
                LocalDate.of(2026, 12, 25), LocalDate.of(2026, 12, 26),
                "https://img.example.test/p.jpg", "https://ticket.yes24.com/Perf/" + externalId);
    }
}
