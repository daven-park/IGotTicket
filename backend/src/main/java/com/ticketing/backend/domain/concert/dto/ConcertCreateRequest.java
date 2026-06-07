package com.ticketing.backend.domain.concert.dto;

import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import jakarta.validation.constraints.FutureOrPresent;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import jakarta.validation.Valid;

import java.time.LocalDateTime;
import java.util.List;

public record ConcertCreateRequest(
        @NotBlank @Size(max = 200) String title,
        @NotBlank @Size(max = 100) String artist,
        @NotBlank @Size(max = 200) String venue,
        @NotNull @FutureOrPresent LocalDateTime concertDate,
        @Min(1) int totalSeats,
        @Min(0) int availableSeats,
        @Min(0) int price,
        @Size(max = 500) String imageUrl,
        ConcertStatus status,
        @NotEmpty List<@Valid SeatPlanRequest> seatPlans
) {
}
