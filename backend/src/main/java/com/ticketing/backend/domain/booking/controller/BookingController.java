package com.ticketing.backend.domain.booking.controller;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.dto.BookingResponse;
import com.ticketing.backend.domain.booking.service.BookingService;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.domain.queue.service.QueueAvailabilityService;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.filter.QueueAdmissionFilter;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/bookings")
@RequiredArgsConstructor
public class BookingController {

    private final BookingService bookingService;
    private final QueueAdmissionService queueAdmissionService;
    private final QueueAvailabilityService queueAvailabilityService;

    @PostMapping
    public ResponseEntity<ApiResponse<BookingResponse>> createBooking(
            Authentication authentication,
            @RequestAttribute(value = QueueAdmissionFilter.QUEUE_ADMISSION_ATTRIBUTE, required = false)
            QueueAdmission admission,
            @RequestBody @Valid BookingCreateRequest request
    ) {
        if (admission == null && queueAvailabilityService.isQueueRequired(request.concertId())) {
            throw new ForbiddenException("대기열 입장 토큰이 필요합니다.");
        }
        if (admission != null && !admission.concertId().equals(request.concertId())) {
            queueAdmissionService.releaseAdmissionClaim(admission);
            throw new ForbiddenException("다른 콘서트의 입장 토큰은 사용할 수 없습니다.");
        }
        BookingResponse response;
        try {
            response = bookingService.createBooking(authentication, request);
        } catch (RuntimeException exception) {
            if (admission != null) {
                // DB 예매가 실패하면 짧은 claim만 반환하고 token/READY 권한은 보존한다.
                queueAdmissionService.releaseAdmissionClaim(admission);
            }
            throw exception;
        }

        if (admission != null) {
            // DB 예매가 성공한 뒤 Redis 소비가 실패하면 claim을 즉시 반환하지 않는다.
            // 같은 token이 다른 좌석 예매로 재사용되는 것보다 60초 재시도 제한이 안전하다.
            queueAdmissionService.completeAdmission(admission);
        }
        return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(response));
    }

    @GetMapping("/me")
    public ResponseEntity<ApiResponse<List<BookingResponse>>> getMyBookings(Authentication authentication) {
        return ResponseEntity.ok(ApiResponse.success(bookingService.getMyBookings(authentication)));
    }

    @DeleteMapping("/{bookingId}")
    public ResponseEntity<Void> cancelBooking(Authentication authentication, @PathVariable Long bookingId) {
        bookingService.cancelBooking(authentication, bookingId);
        return ResponseEntity.noContent().build();
    }

}
