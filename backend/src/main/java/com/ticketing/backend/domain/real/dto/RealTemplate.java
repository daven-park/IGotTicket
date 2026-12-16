package com.ticketing.backend.domain.real.dto;

import java.util.List;

public record RealTemplate(
        String templateId,
        String artist,
        String title,
        String venue,
        String flow,
        String imageUrl,
        List<Round> rounds,
        boolean exclusiveSale,
        Integer intermissionMinutes
) {
    public record Round(int round, String startsAt) {}
}
