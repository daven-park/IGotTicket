package com.ticketing.backend.domain.practice.dto;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Positive;

public record PracticeResultRequest(
        @NotNull @Pattern(regexp = "^(practice|challenge)$") String mode,
        @NotNull @Pattern(regexp = "^(basic|nol|interpark|melon|yes24)$") String siteId,
        @Pattern(regexp = "^(kspo-dome|gocheok-skydome|olympic-hall)$") String venueId,
        @NotNull @Positive @Max(PracticeResultRequest.MAX_REACHED_ROUND) Integer reachedRound,
        @NotNull @Positive @Max(PracticeResultRequest.MAX_TOTAL_MS) Long totalMs
) {
    public static final int MAX_REACHED_ROUND = 10_000;
    public static final long MAX_TOTAL_MS = 86_400_000L;

    @AssertTrue(message = "연습 모드는 공연장이 필요하고 챌린지 모드는 공연장을 지정할 수 없습니다.")
    public boolean isVenueConsistent() {
        if ("practice".equals(mode)) return venueId != null;
        if ("challenge".equals(mode)) return venueId == null;
        return true;
    }
}
