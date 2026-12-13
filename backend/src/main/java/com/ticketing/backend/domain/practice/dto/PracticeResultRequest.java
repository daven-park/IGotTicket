package com.ticketing.backend.domain.practice.dto;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;

public record PracticeResultRequest(
        @NotNull @Pattern(regexp = "^(practice|challenge|quick-click)$") String mode,
        @NotNull @Pattern(regexp = "^(basic|nol|interpark|melon|yes24)$") String siteId,
        @Pattern(regexp = "^(kspo-dome|gocheok-skydome|olympic-hall)$") String venueId,
        @NotNull @PositiveOrZero @Max(PracticeResultRequest.MAX_REACHED_ROUND) Integer reachedRound,
        @NotNull @PositiveOrZero @Max(PracticeResultRequest.MAX_TOTAL_MS) Long totalMs,
        @Pattern(regexp = PracticeResultRequest.SUBMISSION_ID_PATTERN) String submissionId
) {
    public static final int MAX_REACHED_ROUND = 10_000;
    public static final long MAX_TOTAL_MS = 86_400_000L;
    public static final String SUBMISSION_ID_PATTERN =
            "(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}";
    private static final long MAX_QUICK_CLICK_MS = 120_000L;

    public PracticeResultRequest(String mode, String siteId, String venueId, Integer reachedRound, Long totalMs) {
        this(mode, siteId, venueId, reachedRound, totalMs, null);
    }

    @AssertTrue(message = "연습 모드는 공연장이 필요하고 챌린지 모드는 공연장을 지정할 수 없습니다.")
    public boolean isVenueConsistent() {
        if ("practice".equals(mode)) return venueId != null;
        if ("challenge".equals(mode)) return venueId == null;
        return true;
    }

    @AssertTrue(message = "게임 모드에 맞는 예매 흐름, 공연장, 라운드, 시간을 입력해 주세요.")
    public boolean isResultConsistent() {
        if ("quick-click".equals(mode)) {
            return "basic".equals(siteId) && venueId == null && Integer.valueOf(0).equals(reachedRound)
                    && totalMs != null && totalMs <= MAX_QUICK_CLICK_MS;
        }
        return !Integer.valueOf(0).equals(reachedRound) && !Long.valueOf(0L).equals(totalMs);
    }
}
