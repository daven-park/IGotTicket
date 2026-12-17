package com.ticketing.backend.domain.practice.dto;

import java.util.Set;

public record PracticeRankingQuery(String mode, String siteId, String venueId, String period, int limit) {
    private static final Set<String> MODES = Set.of("practice", "challenge");
    private static final Set<String> SITES = Set.of("basic", "nol", "interpark", "melon", "yes24");
    private static final Set<String> VENUES = Set.of("kspo-dome", "gocheok-skydome", "olympic-hall");
    private static final Set<String> PERIODS = Set.of("ALL", "DAILY", "WEEKLY", "WEEK_KST");
    public static final int MAX_LIMIT = 50;

    public PracticeRankingQuery {
        if (mode == null || !MODES.contains(mode)) throw new IllegalArgumentException("잘못된 게임 모드입니다.");
        if (siteId == null || !SITES.contains(siteId)) throw new IllegalArgumentException("잘못된 예매 흐름입니다.");
        if (period == null || !PERIODS.contains(period)) throw new IllegalArgumentException("잘못된 랭킹 기간입니다.");
        if (limit < 1 || limit > MAX_LIMIT) throw new IllegalArgumentException("랭킹 개수는 1~50이어야 합니다.");
        if (mode.equals("practice") && (venueId == null || !VENUES.contains(venueId))) {
            throw new IllegalArgumentException("연습 공연장을 지정해 주세요.");
        }
        if (mode.equals("challenge") && venueId != null) {
            throw new IllegalArgumentException("챌린지 랭킹에는 공연장을 지정할 수 없습니다.");
        }
    }
}
