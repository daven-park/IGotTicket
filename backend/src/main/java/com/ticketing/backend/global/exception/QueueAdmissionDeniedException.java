package com.ticketing.backend.global.exception;

public class QueueAdmissionDeniedException extends RuntimeException {
    public QueueAdmissionDeniedException(String message) {
        super(message);
    }
}
