package com.ticketing.backend.global.exception;

import com.ticketing.backend.global.response.ApiResponse;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GlobalExceptionHandlerTest {

    private final GlobalExceptionHandler handler = new GlobalExceptionHandler();

    @Test
    void mapsRedisReservationOutageToServiceUnavailable() {
        ResponseEntity<ApiResponse<Void>> response = handler.handleReservationUnavailable(
                new ReservationUnavailableException("redis down", new RuntimeException())
        );

        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, response.getStatusCode());
        assertEquals(false, response.getBody().success());
    }
}
