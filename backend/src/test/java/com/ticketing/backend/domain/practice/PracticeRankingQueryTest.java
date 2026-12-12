package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DisplayName("PRAC-15 공개 랭킹 질의 검증")
class PracticeRankingQueryTest {

    @Test
    @DisplayName("UIR-CLICK-04 rejects a quick-click ranking query")
    void rejectsQuickClickMode() {
        assertThatThrownBy(() -> new PracticeRankingQuery("quick-click", "basic", null, "ALL", 10))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("게임 모드");
    }

    @Test
    @DisplayName("mode가 null이면 거부한다")
    void rejectsNullMode() {
        assertThatThrownBy(() -> new PracticeRankingQuery(null, "basic", "kspo-dome", "ALL", 10))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("게임 모드");
    }

    @Test
    @DisplayName("siteId가 null이면 거부한다")
    void rejectsNullSiteId() {
        assertThatThrownBy(() -> new PracticeRankingQuery("practice", null, "kspo-dome", "ALL", 10))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("예매 흐름");
    }

    @Test
    @DisplayName("period가 null이면 거부한다")
    void rejectsNullPeriod() {
        assertThatThrownBy(() -> new PracticeRankingQuery("practice", "basic", "kspo-dome", null, 10))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("랭킹 기간");
    }
}
