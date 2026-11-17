package com.ticketing.backend.global.exception;

public class ReservationUnavailableException extends RuntimeException {
    public ReservationUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
