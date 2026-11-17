package com.ticketing.backend.domain.queue.controller;

import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QueueControllerTest {

    @Mock
    private QueueService queueService;

    @Mock
    private QueueSseEmitterRegistry queueSseEmitterRegistry;

    @Mock
    private Authentication authentication;

    @Captor
    private ArgumentCaptor<SseEmitter> emitterCaptor;

    @Test
    @DisplayName("SSE 초기화 중 READY 수신 직후 exit으로 세션이 삭제돼도 500으로 실패하지 않는다")
    void statusCompletesStreamWhenSessionIsDeletedDuringSecondStatusRead() {
        UUID sessionUuid = UUID.randomUUID();
        QueueStatusResponse waiting = new QueueStatusResponse(
                sessionUuid, 1L, 1L, 1L, QueueSessionStatus.WAITING
        );
        QueueController controller = new QueueController(queueService, queueSseEmitterRegistry, queueProperties());

        when(queueService.getStatus(authentication, sessionUuid))
                .thenReturn(waiting)
                .thenThrow(new EntityNotFoundException("대기열 세션을 찾을 수 없습니다."));
        doNothing().when(queueSseEmitterRegistry).register(eq(sessionUuid), emitterCaptor.capture());

        ResponseEntity<SseEmitter> response = controller.status(authentication, sessionUuid);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isSameAs(emitterCaptor.getValue());
        verify(queueSseEmitterRegistry).complete(sessionUuid);
    }

    @Test
    @DisplayName("종료된 세션으로 늦게 도착한 SSE 재연결은 예외 body 없이 404로 끝낸다")
    void statusReturnsNotFoundWithoutRegisteringEmitterForDeletedSession() {
        UUID sessionUuid = UUID.randomUUID();
        QueueController controller = new QueueController(queueService, queueSseEmitterRegistry, queueProperties());

        when(queueService.getStatus(authentication, sessionUuid))
                .thenThrow(new EntityNotFoundException("대기열 세션을 찾을 수 없습니다."));

        ResponseEntity<SseEmitter> response = controller.status(authentication, sessionUuid);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        assertThat(response.getBody()).isNull();
        verify(queueSseEmitterRegistry, org.mockito.Mockito.never())
                .register(org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.any());
    }

    private QueueProperties queueProperties() {
        return new QueueProperties(50, 5, 300, 1000, 1_800_000, 900, 300, 60);
    }

}
