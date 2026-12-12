package com.ticketing.backend.domain.real.dto;

import java.util.List;

public record RealTemplatesResponse(
        List<RealTemplate> templates,
        List<SeatOption> seatOptions,
        List<Integer> botOptions,
        List<Integer> waitOptions,
        int defaultWaitMinutes
) {
    public record SeatOption(int seatCount, boolean available) {}
}
