package com.ticketing.backend.domain.practice.service;

import java.util.List;
import java.util.Map;

public interface RankingNames {
    Map<Long, String> publicNames(List<Long> userIds);
}
