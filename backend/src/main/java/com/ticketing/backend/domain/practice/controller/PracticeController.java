package com.ticketing.backend.domain.practice.controller;

import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/practice")
@RequiredArgsConstructor
public class PracticeController {
    private final PracticeService service;

    @PostMapping("/results")
    public ResponseEntity<ApiResponse<PracticeResultResponse>> submit(
            @AuthenticationPrincipal AuthenticatedUser principal, @RequestBody @Valid PracticeResultRequest request) {
        if (principal == null || principal.getId() == null) throw new UnauthorizedException("인증이 필요합니다.");
        return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(service.submit(principal.getId(), request)));
    }
}
