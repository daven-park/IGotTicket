package com.ticketing.backend.domain.point.dto;

public record PointsSummary(long balance, Today today) {

    public record Today(long challengeGranted, int challengeCap, long personalPaidRounds, int personalCap,
                        long betsPlaced, int betCap, long gameGranted) {}
}
