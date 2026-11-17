package com.ticketing.backend.global.exception;

public class QueueAdmissionNotReadyException extends RuntimeException {
    public QueueAdmissionNotReadyException(String message) {
        super(message);
    }
}
