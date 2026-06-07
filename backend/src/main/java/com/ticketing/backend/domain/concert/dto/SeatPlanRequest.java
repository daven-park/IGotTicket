package com.ticketing.backend.domain.concert.dto;

import com.ticketing.backend.domain.concert.entity.SeatGrade;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record SeatPlanRequest(
        @NotBlank @Size(max = 10) String section,
        @NotNull SeatGrade grade,
        @Min(0) int price,
        @Min(1) int seatCount,
        @Min(1) int seatsPerRow
) {
}
