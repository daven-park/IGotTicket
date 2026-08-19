package com.ticketing.backend.domain.queue.controller;

import com.ticketing.backend.domain.queue.dto.*;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.persistence.EntityNotFoundException;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.UUID;

@RestController
@RequestMapping("/api/queue")
@RequiredArgsConstructor
public class QueueController {
    static final String SSE_EMITTER_ATTRIBUTE = QueueController.class.getName() + ".sseEmitter";

    private final QueueService queueService;
    private final QueueSseEmitterRegistry queueSseEmitterRegistry;

    @PostMapping("/enter")
    public ResponseEntity<ApiResponse<QueueEnterResponse>> enter(Authentication authentication, @RequestBody @Valid QueueEnterRequest request) {
        QueueEnterResponse response = queueService.enter(authentication, request);

        HttpStatus status = response.reused() ? HttpStatus.OK : HttpStatus.CREATED;
        return ResponseEntity.status(status).body(ApiResponse.success(response));
    }

    @PostMapping("/exit")
    public ResponseEntity<Void> exit(Authentication authentication, @RequestBody @Valid QueueExitRequest request) {
        queueService.exit(authentication, request);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/replace")
    public ResponseEntity<ApiResponse<QueueEnterResponse>> replace(
            Authentication authentication,
            @RequestBody @Valid QueueReplaceRequest request
    ) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success(queueService.replace(authentication, request)));
    }

    @PostMapping("/takeover")
    public ResponseEntity<ApiResponse<QueueEnterResponse>> takeOver(
            Authentication authentication,
            @RequestBody @Valid QueueTakeoverRequest request
    ) {
        return ResponseEntity.ok(ApiResponse.success(queueService.takeOver(authentication, request)));
    }

    @GetMapping(value = "/status/{uuid}", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter status(
            Authentication authentication,
            @PathVariable UUID uuid,
            HttpServletRequest request
    ) {
        // SseEmitter.complete() 이후의 Servlet ASYNC dispatch에서는 최초 handler 결과를 재사용한다.
        // controller를 다시 수행하면 이미 exit된 session을 읽어 불필요한 500이 발생할 수 있다.
        if (request.getDispatcherType() == DispatcherType.ASYNC) {
            Object existingEmitter = request.getAttribute(SSE_EMITTER_ATTRIBUTE);
            if (existingEmitter instanceof SseEmitter emitter) {
                return emitter;
            }
        }

        // 수정: emitter를 등록하기 전에 세션 존재 여부와 소유권을 먼저 검증한다.
        try {
            queueService.getStatus(authentication, uuid);
        } catch (EntityNotFoundException exception) {
            if (request.getDispatcherType() != DispatcherType.ASYNC) {
                throw exception;
            }

            // READY를 받은 클라이언트가 exit한 뒤 SseEmitter 완료로 ASYNC dispatch가 발생할 수 있다.
            // 이 dispatch는 이미 끝난 연결의 후처리이므로, 삭제된 세션을 다시 500으로 만들지 않는다.
            queueSseEmitterRegistry.complete(uuid);
            SseEmitter completedEmitter = new SseEmitter(60 * 1000L * 30);
            completedEmitter.complete();
            return completedEmitter;
        }

        SseEmitter emitter = new SseEmitter(60 * 1000L * 30);
        request.setAttribute(SSE_EMITTER_ATTRIBUTE, emitter);
        queueSseEmitterRegistry.register(uuid, emitter);

        // 등록 직후 상태를 다시 읽어 연결-상태변경 사이의 누락 가능성을 줄인다.
        // 단, READY 이벤트를 받은 클라이언트가 즉시 exit하면 이 짧은 구간에 세션이 삭제될 수 있다.
        QueueStatusResponse statusResponse;
        try {
            statusResponse = queueService.getStatus(authentication, uuid);
        } catch (EntityNotFoundException ignored) {
            // 이미 전송된 READY를 받은 뒤의 정상적인 exit 경쟁 조건이다.
            // SSE 응답을 500으로 바꾸지 않고 등록한 emitter만 종료한다.
            queueSseEmitterRegistry.complete(uuid);
            return emitter;
        }
        queueSseEmitterRegistry.send(uuid, statusResponse);

        if (statusResponse.status() != QueueSessionStatus.WAITING) {
            queueSseEmitterRegistry.complete(uuid);
        }

        return emitter;
    }

    @GetMapping("/status/{uuid}/snapshot")
    public ResponseEntity<ApiResponse<QueueStatusResponse>> statusSnapshot(
            Authentication authentication,
            @PathVariable UUID uuid
    ) {
        return ResponseEntity.ok(ApiResponse.success(queueService.getStatus(authentication, uuid)));
    }

    @GetMapping("/token/{uuid}")
    public ResponseEntity<ApiResponse<QueueTokenResponse>> issueToken(
            Authentication authentication,
            @PathVariable UUID uuid,
            @RequestHeader("X-Queue-Client-Id") String clientId
    ) {
        return ResponseEntity.ok(
                ApiResponse.success(queueService.issueToken(authentication, uuid, clientId))
        );
    }
}
