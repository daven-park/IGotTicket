package com.ticketing.backend.global.exception;

import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.observability.Phase7RequestDiagnostics;
import jakarta.persistence.EntityNotFoundException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpHeaders;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.async.AsyncRequestTimeoutException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import java.util.stream.Collectors;

@RestControllerAdvice
@Slf4j
public class GlobalExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiResponse<Void>> handleValidation(MethodArgumentNotValidException e) {
        String message = e.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(this::toFieldMessage)
                .collect(Collectors.joining(", "));
        return ResponseEntity.badRequest().body(ApiResponse.failure(message));
    }

    @ExceptionHandler(DuplicateEmailException.class)
    public ResponseEntity<ApiResponse<Void>> handleDuplicateEmail(DuplicateEmailException e) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(BookingConflictException.class)
    public ResponseEntity<ApiResponse<Void>> handleBookingConflict(BookingConflictException e) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(ForbiddenException.class)
    public ResponseEntity<ApiResponse<Void>> handleForbidden(ForbiddenException e) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(ReservationUnavailableException.class)
    public ResponseEntity<ApiResponse<Void>> handleReservationUnavailable(ReservationUnavailableException e) {
        // 부하 상황의 예상 가능한 503에 stack trace를 반복 기록하면 장애 자체를 증폭시킬 수 있다.
        log.warn("Seat reservation system is unavailable: {}", e.getMessage());
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(ApiResponse.failure("좌석 선점 시스템이 일시적으로 응답하지 않습니다. 잠시 후 다시 시도해주세요."));
    }

    @ExceptionHandler(ConcertUpdateNotAllowedException.class)
    public ResponseEntity<ApiResponse<Void>> handleConcertUpdateNotAllowed(ConcertUpdateNotAllowedException e) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(UnauthorizedException.class)
    public ResponseEntity<ApiResponse<Void>> handleUnauthorized(UnauthorizedException e) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(LoginOverloadedException.class)
    public ResponseEntity<ApiResponse<Void>> handleLoginOverloaded(LoginOverloadedException e) {
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .header(HttpHeaders.RETRY_AFTER, String.valueOf(e.retryAfterSeconds()))
                .body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(QueryTimeoutException.class)
    public ResponseEntity<ApiResponse<Void>> handleQueryTimeout(QueryTimeoutException e) {
        // Redis/DB overload is transient. Clients can safely retry idempotent queue entry
        // with the same clientId rather than treating a timeout as a permanent server error.
        var code = Phase7RequestDiagnostics.failure(Phase7RequestDiagnostics.Source.CONTROLLER, e);
        log.warn("request_failure source=CONTROLLER code={} status=503", code);
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.RETRY_AFTER, "1")
                .body(ApiResponse.failure("요청 처리 시스템이 일시적으로 지연되고 있습니다. 잠시 후 다시 시도해주세요."));
    }

    @ExceptionHandler(QueueEntryContendedException.class)
    public ResponseEntity<ApiResponse<Void>> handleQueueEntryContended(QueueEntryContendedException e) {
        log.warn("queue_entry_retry_exhausted reason=snapshot_unavailable");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.RETRY_AFTER, "1")
                .body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(EntityNotFoundException.class)
    public ResponseEntity<ApiResponse<Void>> handleNotFound(EntityNotFoundException e) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(ApiResponse.failure(e.getMessage()));
    }

    // Malformed or out-of-int-range request parameters (e.g. page=abc) are client errors, not 500.
    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiResponse<Void>> handleArgumentTypeMismatch(MethodArgumentTypeMismatchException e) {
        return ResponseEntity.badRequest().body(ApiResponse.failure("요청 파라미터 형식이 올바르지 않습니다: " + e.getName()));
    }

    @ExceptionHandler(RealModeException.class)
    public ResponseEntity<ApiResponse<Void>> handleRealMode(RealModeException e) {
        return ResponseEntity.status(e.getStatus()).body(ApiResponse.failure(e.getMessage(), e.getCode()));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiResponse<Void>> handleIllegalArgument(IllegalArgumentException e) {
        return ResponseEntity.badRequest().body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(QueueAdmissionNotReadyException.class)
    public ResponseEntity<ApiResponse<Void>> handleQueueAdmissionNotReady(QueueAdmissionNotReadyException e) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(QueueSessionExpiredException.class)
    public ResponseEntity<ApiResponse<Void>> handleQueueSessionExpired(QueueSessionExpiredException e) {
        return ResponseEntity.status(HttpStatus.GONE).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(QueueAdmissionDeniedException.class)
    public ResponseEntity<ApiResponse<Void>> handleQueueAdmissionDenied(QueueAdmissionDeniedException e) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(ApiResponse.failure(e.getMessage()));
    }

    @ExceptionHandler(AsyncRequestTimeoutException.class)
    public void handleAsyncRequestTimeout(AsyncRequestTimeoutException e) {
        // SSE는 이미 text/event-stream 응답을 시작한 뒤 Servlet async timeout으로 끝날 수 있다.
        // 이 시점에 JSON ApiResponse를 쓰면 HttpMessageNotWritableException이 연쇄 발생한다.
        // emitter registry는 onTimeout에서 연결만 정리하고, 여기서는 응답 본문 없이 종료한다.
        log.debug("Async request timed out after the response started");
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiResponse<Void>> handleUnhandled(Exception e) {
        log.error("Unhandled exception", e);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(ApiResponse.failure("서버 내부 오류가 발생했습니다."));
    }

    private String toFieldMessage(FieldError error) {
        return error.getField() + ": " + error.getDefaultMessage();
    }
}
