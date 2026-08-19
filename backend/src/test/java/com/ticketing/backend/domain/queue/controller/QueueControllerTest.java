package com.ticketing.backend.domain.queue.controller;

import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import jakarta.persistence.EntityNotFoundException;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QueueControllerTest {

    @Mock
    private QueueService queueService;

    @Mock
    private QueueSseEmitterRegistry queueSseEmitterRegistry;

    @Mock
    private Authentication authentication;

    @Mock
    private HttpServletRequest request;

    @Captor
    private ArgumentCaptor<SseEmitter> emitterCaptor;

    @Test
    @DisplayName("SSE 초기화 중 READY 수신 직후 exit으로 세션이 삭제돼도 500으로 실패하지 않는다")
    void statusCompletesStreamWhenSessionIsDeletedDuringSecondStatusRead() {
        UUID sessionUuid = UUID.randomUUID();
        QueueStatusResponse waiting = new QueueStatusResponse(
                sessionUuid, 1L, 1L, 1L, QueueSessionStatus.WAITING
        );
        QueueController controller = new QueueController(queueService, queueSseEmitterRegistry);

        when(queueService.getStatus(authentication, sessionUuid))
                .thenReturn(waiting)
                .thenThrow(new EntityNotFoundException("대기열 세션을 찾을 수 없습니다."));
        doNothing().when(queueSseEmitterRegistry).register(eq(sessionUuid), emitterCaptor.capture());

        SseEmitter emitter = controller.status(authentication, sessionUuid, request);

        assertThat(emitter).isSameAs(emitterCaptor.getValue());
        verify(queueSseEmitterRegistry).complete(sessionUuid);
    }

    @Test
    @DisplayName("종료된 SSE의 ASYNC dispatch는 삭제된 세션을 다시 500으로 처리하지 않는다")
    void statusCompletesStreamWhenAsyncDispatchFindsDeletedSession() {
        UUID sessionUuid = UUID.randomUUID();
        QueueController controller = new QueueController(queueService, queueSseEmitterRegistry);
        when(request.getDispatcherType()).thenReturn(DispatcherType.ASYNC);
        when(queueService.getStatus(authentication, sessionUuid))
                .thenThrow(new EntityNotFoundException("대기열 세션을 찾을 수 없습니다."));

        SseEmitter emitter = controller.status(authentication, sessionUuid, request);

        assertThat(emitter).isNotNull();
        verify(queueSseEmitterRegistry).complete(sessionUuid);
    }

    @Test
    @DisplayName("SSE 완료 뒤 ASYNC dispatch는 최초 emitter를 재사용하고 상태를 다시 조회하지 않는다")
    void statusReusesOriginalEmitterOnAsyncDispatch() {
        UUID sessionUuid = UUID.randomUUID();
        SseEmitter originalEmitter = new SseEmitter();
        QueueController controller = new QueueController(queueService, queueSseEmitterRegistry);
        when(request.getDispatcherType()).thenReturn(DispatcherType.ASYNC);
        when(request.getAttribute(QueueController.SSE_EMITTER_ATTRIBUTE)).thenReturn(originalEmitter);

        SseEmitter emitter = controller.status(authentication, sessionUuid, request);

        assertThat(emitter).isSameAs(originalEmitter);
        verifyNoInteractions(queueService, queueSseEmitterRegistry);
    }
}
