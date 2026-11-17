package com.ticketing.backend.global.exception;

import com.ticketing.backend.global.response.ApiResponse;
import org.junit.jupiter.api.Test;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.context.request.async.AsyncRequestTimeoutException;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GlobalExceptionHandlerTest {

    private final GlobalExceptionHandler handler = new GlobalExceptionHandler();

    @Test
    void mapsQueueEntryContentionToRetryableServiceUnavailable() {
        ResponseEntity<ApiResponse<Void>> response = handler.handleQueueEntryContended(
                new QueueEntryContendedException());
        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, response.getStatusCode());
        assertEquals("1", response.getHeaders().getFirst(HttpHeaders.RETRY_AFTER));
        assertEquals(false, response.getBody().success());
    }

    @Test
    void mapsRedisReservationOutageToServiceUnavailable() {
        // Redis 선점 장애가 일반 500이 아니라 클라이언트가 재시도할 수 있는 503으로 변환되는지 검증한다.
        ResponseEntity<ApiResponse<Void>> response = handler.handleReservationUnavailable(
                new ReservationUnavailableException("redis down", new RuntimeException())
        );

        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, response.getStatusCode());
        assertEquals(false, response.getBody().success());
    }

    @Test
    void mapsTransientDataStoreTimeoutToRetryableServiceUnavailable() {
        ResponseEntity<ApiResponse<Void>> response = handler.handleQueryTimeout(
                new QueryTimeoutException("Redis command timed out")
        );

        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, response.getStatusCode());
        assertEquals("1", response.getHeaders().getFirst(HttpHeaders.RETRY_AFTER));
        assertEquals(false, response.getBody().success());
    }

    @Test
    void completesSseAsyncTimeoutWithoutWritingJsonErrorResponse() {
        // text/event-stream 응답이 시작된 뒤의 timeout은 JSON ApiResponse를 작성하면 안 된다.
        // 반환값이 없는 전용 handler가 예외를 소비해 범용 500 handler까지 전파되지 않는다.
        assertDoesNotThrow(() -> handler.handleAsyncRequestTimeout(new AsyncRequestTimeoutException()));
    }
}
