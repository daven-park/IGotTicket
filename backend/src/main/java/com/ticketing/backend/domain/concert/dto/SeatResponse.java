package com.ticketing.backend.domain.concert.dto;

import com.ticketing.backend.domain.concert.entity.Seat;

public record SeatResponse(
        Long id,
        Long concertId,
        String section,
        String row,
        int number,
        String grade,
        int price,
        String status
) {
    public static SeatResponse from(Seat seat) {
        return new SeatResponse(
                seat.getId(),
                seat.getConcert().getId(),
                seat.getSection(),
                seat.getSeatRow(),
                seat.getSeatNumber(),
                seat.getGrade().name(),
                seat.getPrice(),
                seat.getStatus().name()
        );
    }
}

