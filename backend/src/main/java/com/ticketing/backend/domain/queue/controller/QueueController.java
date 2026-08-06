package com.ticketing.backend.domain.queue.controller;

import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueEnterResponse;
import com.ticketing.backend.domain.queue.dto.QueueExitRequest;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/queue")
@RequiredArgsConstructor
public class QueueController {
    private final QueueService queueService;

    @PostMapping("/enter")
    public ResponseEntity<ApiResponse<QueueEnterResponse>> enter(Authentication authentication, @RequestBody @Valid QueueEnterRequest request) {
        QueueEnterResponse response = queueService.enter(authentication, request);

        return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(response));
    }

    @PostMapping("/exit")
    public ResponseEntity<Void> exit(Authentication authentication, @RequestBody @Valid QueueExitRequest request) {
        queueService.exit(authentication, request);
        return ResponseEntity.noContent().build();
    }
}
