package com.ticketing.backend.domain.real.bot;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.assertj.core.api.Assertions.assertThat;

@DisplayName("UIR-REAL-04")
class ClickRankTest {

    @Test
    @DisplayName("UIR-REAL-04 Java 분포의 빠른 가상 인원 수가 프런트 참조값과 일치한다")
    void fasterVirtual_matchesFrontend() {
        long[] times = {0, 214, 1000, 3512, 10000, 30000, 120000, 120001};
        int[] expected = {0, 211, 951, 2961, 6320, 9501, 9998, 9999};

        for (int index = 0; index < times.length; index++) {
            assertThat(ClickRank.fasterVirtual(times[index], 1)).isEqualTo(expected[index]);
            assertThat(ClickRank.fasterVirtual(times[index], 10_000)).isEqualTo(0);
            assertThat(ClickRank.fasterVirtual(times[index], 10_001)).isEqualTo(0);
        }
    }

    @Test
    @DisplayName("UIR-REAL-04 같은 시드와 봇 수는 같은 클릭 시각을 만든다")
    void clickTimes_sameSeed_areDeterministicAndFollowDistribution() {
        long[] times = ClickRank.clickTimes(42L, 3000);
        long[] sameSeed = ClickRank.clickTimes(42L, 3000);
        long[] differentSeed = ClickRank.clickTimes(43L, 3000);

        assertThat(times).hasSize(3000).isEqualTo(sameSeed).isNotEqualTo(differentSeed);
        assertThat(Arrays.stream(times).min().orElseThrow()).isGreaterThanOrEqualTo(0);
        assertThat(Arrays.stream(times).max().orElseThrow()).isLessThanOrEqualTo(120_000);
        assertThat(Arrays.stream(times).filter(time -> time <= 10_000).count()).isBetween(1780L, 2010L);
        assertThat(Arrays.stream(times).filter(time -> time <= 30_000).count()).isBetween(2800L, 2900L);
    }
}
