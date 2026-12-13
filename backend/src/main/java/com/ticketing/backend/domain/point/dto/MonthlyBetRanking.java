package com.ticketing.backend.domain.point.dto;

import java.util.List;

public record MonthlyBetRanking(String month, List<Item> items, Item me) {

    public record Item(long rank, String nickname, long wins, long wonPoints) {}
}
