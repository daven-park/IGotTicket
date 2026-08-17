package com.ticketing.backend.global.exception;

public class QueueSessionExpiredException extends RuntimeException {
    public QueueSessionExpiredException(String message) {
        super(message);
    }
}
