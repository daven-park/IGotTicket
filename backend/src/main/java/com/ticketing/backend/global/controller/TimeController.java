package com.ticketing.backend.global.controller;

import com.ticketing.backend.global.response.ApiResponse;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.time.Clock;

@RestController
@RequestMapping("/api/time")
public class TimeController {

    private final Clock clock;

    public TimeController(@Qualifier("practiceClock") Clock clock) {
        this.clock = clock;
    }

    @GetMapping
    public ResponseEntity<ApiResponse<TimeResponse>> getTime() {
        return ResponseEntity.ok(ApiResponse.success(new TimeResponse(clock.millis())));
    }

    public record TimeResponse(long serverEpochMs) {}
}
