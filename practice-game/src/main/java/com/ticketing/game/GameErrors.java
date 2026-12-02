package com.ticketing.game;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.global.response.ApiResponse;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import java.util.stream.Collectors;

@RestControllerAdvice(assignableTypes = PracticeController.class)
class GameErrors {
    @ExceptionHandler(CorePracticeClient.CallerRejected.class)
    ResponseEntity<ApiResponse<Void>> rejected() {
        return ResponseEntity.status(401).body(ApiResponse.failure("인증이 필요합니다."));
    }

    @ExceptionHandler(CorePracticeClient.BridgeUnavailable.class)
    ResponseEntity<ApiResponse<Void>> unavailable() {
        return ResponseEntity.status(503).header("Retry-After", "1")
                .body(ApiResponse.failure("인증 확인 시스템이 일시적으로 지연되고 있습니다. 잠시 후 다시 시도해주세요."));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ApiResponse<Void>> invalid(IllegalArgumentException error) {
        return ResponseEntity.badRequest().body(ApiResponse.failure(error.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiResponse<Void>> invalidFields(MethodArgumentNotValidException error) {
        String message = error.getBindingResult().getFieldErrors().stream()
                .map(this::fieldMessage).collect(Collectors.joining(", "));
        return ResponseEntity.badRequest().body(ApiResponse.failure(message));
    }

    @ExceptionHandler(QueryTimeoutException.class)
    ResponseEntity<ApiResponse<Void>> databaseTimeout() {
        return ResponseEntity.status(503).header("Retry-After", "1")
                .body(ApiResponse.failure("요청 처리 시스템이 일시적으로 지연되고 있습니다. 잠시 후 다시 시도해주세요."));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiResponse<Void>> unexpected() {
        return ResponseEntity.internalServerError().body(ApiResponse.failure("서버 내부 오류가 발생했습니다."));
    }

    private String fieldMessage(FieldError error) {
        return error.getField() + ": " + error.getDefaultMessage();
    }
}
