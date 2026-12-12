package com.ticketing.backend.domain.real.controller;

import com.ticketing.backend.domain.real.dto.RealResultResponse;
import com.ticketing.backend.domain.real.dto.RealRoomCreateRequest;
import com.ticketing.backend.domain.real.dto.RealRoomResponse;
import com.ticketing.backend.domain.real.dto.RealTemplatesResponse;
import com.ticketing.backend.domain.real.service.RealRoomService;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/real")
@RequiredArgsConstructor
public class RealRoomController {

    private final RealRoomService service;

    @GetMapping("/templates")
    public ResponseEntity<ApiResponse<RealTemplatesResponse>> templates() {
        return ResponseEntity.ok(ApiResponse.success(service.listTemplates()));
    }

    @PostMapping("/rooms")
    public ResponseEntity<ApiResponse<RealRoomResponse>> create(
            @AuthenticationPrincipal AuthenticatedUser user, @Valid @RequestBody RealRoomCreateRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(service.createRoom(user.getId(), request)));
    }

    @GetMapping("/rooms/active")
    public ResponseEntity<ApiResponse<RealRoomResponse>> active(@AuthenticationPrincipal AuthenticatedUser user) {
        return service.getActiveRoom(user.getId())
                .map(room -> ResponseEntity.ok(ApiResponse.success(room)))
                .orElseGet(() -> ResponseEntity.noContent().build());
    }

    @GetMapping("/rooms/{roomId}")
    public ResponseEntity<ApiResponse<RealRoomResponse>> detail(
            @AuthenticationPrincipal AuthenticatedUser user, @PathVariable Long roomId) {
        return ResponseEntity.ok(ApiResponse.success(service.getRoom(user.getId(), roomId)));
    }

    @GetMapping("/rooms/{roomId}/result")
    public ResponseEntity<ApiResponse<RealResultResponse>> result(
            @AuthenticationPrincipal AuthenticatedUser user, @PathVariable Long roomId) {
        return ResponseEntity.ok(ApiResponse.success(service.getResult(user.getId(), roomId)));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiResponse<Void>> unreadableBody() {
        return ResponseEntity.badRequest().body(ApiResponse.failure("요청 본문 형식이 올바르지 않습니다."));
    }
}
