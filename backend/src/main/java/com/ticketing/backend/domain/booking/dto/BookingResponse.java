package com.ticketing.backend.domain.booking.dto;

import com.ticketing.backend.domain.booking.entity.Booking;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.SeatResponse;

import java.time.LocalDateTime;

public record BookingResponse(
        Long id,
        ConcertResponse concert,
        SeatResponse seat,
        Long userId,
        String status,
        LocalDateTime bookedAt,
        int totalPrice
) {
    public static BookingResponse from(Booking booking) {
        return new BookingResponse(
                booking.getId(),
                ConcertResponse.from(booking.getConcert()),
                SeatResponse.from(booking.getSeat()),
                booking.getUser().getId(),
                booking.getStatus().name(),
                booking.getBookedAt(),
                booking.getTotalPrice()
        );
    }
}
