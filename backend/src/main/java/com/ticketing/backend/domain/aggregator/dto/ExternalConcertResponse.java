package com.ticketing.backend.domain.aggregator.dto;

import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;

import java.time.LocalDate;
import java.time.LocalDateTime;

public record ExternalConcertResponse(
        Long id,
        String source,
        String externalId,
        String title,
        String venue,
        LocalDate startDate,
        LocalDate endDate,
        String posterUrl,
        String detailUrl,
        LocalDateTime lastSeenAt
) {
    public static ExternalConcertResponse from(ExternalConcert concert) {
        return new ExternalConcertResponse(
                concert.getId(),
                concert.getSource().name(),
                concert.getExternalId(),
                concert.getTitle(),
                concert.getVenue(),
                concert.getStartDate(),
                concert.getEndDate(),
                concert.getPosterUrl(),
                concert.getDetailUrl(),
                concert.getLastSeenAt()
        );
    }
}
