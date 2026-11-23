package com.ticketing.backend.domain.practice.controller;

import com.ticketing.backend.domain.practice.service.PracticeSubmissionLimitException;
import com.ticketing.backend.global.response.ApiResponse;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@Order(Ordered.HIGHEST_PRECEDENCE)
@RestControllerAdvice(assignableTypes = PracticeController.class)
public class PracticeExceptionHandler {
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiResponse<Void>> unreadableRequest() {
        return ResponseEntity.badRequest().body(ApiResponse.failure("올바른 기록 제출 형식이 아닙니다."));
    }

    @ExceptionHandler(PracticeSubmissionLimitException.class)
    public ResponseEntity<ApiResponse<Void>> limit(PracticeSubmissionLimitException exception) {
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .header(HttpHeaders.RETRY_AFTER, String.valueOf(PracticeSubmissionLimitException.RETRY_AFTER_SECONDS))
                .body(ApiResponse.failure(exception.getMessage()));
    }
}
