package com.ticketing.backend.domain.pet.service;

import lombok.Getter;
import org.springframework.http.HttpStatus;

@Getter
public class PetException extends RuntimeException {

    private final HttpStatus status;
    private final String code;

    public PetException(HttpStatus status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }
}
