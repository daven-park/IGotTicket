package com.ticketing.backend.domain.booking.dto;

import jakarta.validation.constraints.NotNull;

public record BookingCreateRequest(
        @NotNull Long concertId,
        @NotNull Long seatId
) {
}
