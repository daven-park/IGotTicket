package com.ticketing.backend.domain.aggregator.dto;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.global.response.PageResponse;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

public record ExternalConcertPageResponse(
        List<ExternalConcertResponse> content,
        long totalElements,
        int totalPages,
        int page,
        int size,
        Map<ConcertSource, LocalDateTime> lastSeenBySource
) {
    public static ExternalConcertPageResponse from(
            PageResponse<ExternalConcertResponse> page, Map<ConcertSource, LocalDateTime> lastSeenBySource
    ) {
        return new ExternalConcertPageResponse(page.content(), page.totalElements(), page.totalPages(),
                page.page(), page.size(), lastSeenBySource);
    }
}
