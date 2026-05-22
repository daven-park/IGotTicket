package com.ticketing.backend.domain.concert.dto;

import com.ticketing.backend.domain.concert.entity.Concert;

import java.time.LocalDateTime;

public record ConcertResponse(
        Long id,
        String title,
        String artist,
        String venue,
        LocalDateTime concertDate,
        int totalSeats,
        int availableSeats,
        int price,
        String imageUrl,
        String status
) {
    public static ConcertResponse from(Concert concert) {
        return new ConcertResponse(
                concert.getId(),
                concert.getTitle(),
                concert.getArtist(),
                concert.getVenue(),
                concert.getConcertDate(),
                concert.getTotalSeats(),
                concert.getAvailableSeats(),
                concert.getPrice(),
                concert.getImageUrl(),
                concert.getStatus().name()
        );
    }
}

