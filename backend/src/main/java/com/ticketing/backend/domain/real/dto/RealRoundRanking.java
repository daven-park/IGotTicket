package com.ticketing.backend.domain.real.dto;

import java.util.List;

public record RealRoundRanking(int securedCount, int realCount, List<Item> items, Rank me) {

    public record Item(int rank, long clickMs, long totalMs, String nickname) {
    }

    public record Rank(int rank, long clickMs, long totalMs) {
    }
}
