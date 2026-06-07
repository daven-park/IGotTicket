package com.ticketing.backend.global.exception;

public class ConcertUpdateNotAllowedException extends RuntimeException {
    public ConcertUpdateNotAllowedException(String message) {
        super(message);
    }
}
