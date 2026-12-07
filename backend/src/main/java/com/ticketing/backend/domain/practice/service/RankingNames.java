package com.ticketing.backend.domain.practice.service;

import java.util.List;
import java.util.Map;

public interface RankingNames {
    static boolean accepts(String name) {
        return !name.isBlank() && name.length() <= 50;
    }

    Map<Long, String> publicNames(List<Long> userIds);
}
