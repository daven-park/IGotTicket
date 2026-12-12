package com.ticketing.backend.domain.real.exception;

import lombok.Getter;
import org.springframework.http.HttpStatus;

@Getter
public class RealModeException extends RuntimeException {

    private final HttpStatus status;
    private final String code;

    public RealModeException(HttpStatus status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }
}
