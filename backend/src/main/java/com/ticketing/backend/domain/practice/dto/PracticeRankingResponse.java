package com.ticketing.backend.domain.practice.dto;

import java.time.Instant;
import java.util.List;

public record PracticeRankingResponse(String mode, String siteId, String venueId, String period,
                                      Instant generatedAt, List<PracticeRankingEntry> items) {
    public PracticeRankingResponse {
        items = List.copyOf(items);
    }
}
