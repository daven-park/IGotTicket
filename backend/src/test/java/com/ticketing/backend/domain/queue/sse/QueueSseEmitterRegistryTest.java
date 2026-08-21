package com.ticketing.backend.domain.queue.sse;

import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static org.mockito.Mockito.*;

public class QueueSseEmitterRegistryTest {
    private QueueSseEmitterRegistry queueSseEmitterRegistry;

    @BeforeEach
    void setUp() {
        queueSseEmitterRegistry = new QueueSseEmitterRegistry();
    }

    @Test
    @DisplayName("등록된 emitter에 큐 상태 이벤트를 전송한다")
    void sendsQueueStatusToRegisteredEmitter() throws Exception {
        UUID sessionUuid = UUID.randomUUID();

        SseEmitter emitter = mock(SseEmitter.class);

        queueSseEmitterRegistry.register(sessionUuid, emitter);

        QueueStatusResponse status = new QueueStatusResponse(
                sessionUuid,
                1L,
                3L,
                1L,
                QueueSessionStatus.WAITING
        );

        queueSseEmitterRegistry.send(sessionUuid, status);

        verify(emitter, times(1))
                .send(any(SseEmitter.SseEventBuilder.class));
    }

    @Test
    @DisplayName("세션을 완료하면 등록된 모든 emitter를 완료하고 제거한다")
    void completesAndRemovesAllEmittersForSession() throws Exception {
        UUID sessionUuid = UUID.randomUUID();
        SseEmitter firstEmitter = mock(SseEmitter.class);
        SseEmitter secondEmitter = mock(SseEmitter.class);

        queueSseEmitterRegistry.register(sessionUuid, firstEmitter);
        queueSseEmitterRegistry.register(sessionUuid, secondEmitter);

        queueSseEmitterRegistry.complete(sessionUuid);

        verify(firstEmitter).complete();
        verify(secondEmitter).complete();

        QueueStatusResponse status = new QueueStatusResponse(
                sessionUuid,
                1L,
                1L,
                0L,
                QueueSessionStatus.READY
        );

        queueSseEmitterRegistry.send(sessionUuid, status);

        verify(firstEmitter, never())
                .send(any(SseEmitter.SseEventBuilder.class));
        verify(secondEmitter, never())
                .send(any(SseEmitter.SseEventBuilder.class));

    }

    @Test
    @DisplayName("이벤트 전송에 실패한 emitter는 완료 처리 후 제거한다")
    void removesEmitterWhenStatusDeliveryFails() throws Exception {
        UUID sessionUuid = UUID.randomUUID();
        SseEmitter emitter = mock(SseEmitter.class);

        queueSseEmitterRegistry.register(sessionUuid, emitter);

        doThrow(new IOException("connection closed"))
                .when(emitter)
                .send(any(SseEmitter.SseEventBuilder.class));

        QueueStatusResponse status = new QueueStatusResponse(
                sessionUuid,
                1L,
                1L,
                0L,
                QueueSessionStatus.READY
        );

        queueSseEmitterRegistry.send(sessionUuid, status);

        verify(emitter).completeWithError(any(IOException.class));

        queueSseEmitterRegistry.send(sessionUuid, status);

        verify(emitter, times(1))
                .send(any(SseEmitter.SseEventBuilder.class));
    }

    @Test
    @DisplayName("같은 세션에서 한 emitter 전송이 실패해도 다른 emitter에는 이벤트를 전송한다")
    void continuesSendingToOtherEmittersWhenOneEmitterFails() throws Exception {
        UUID sessionUuid = UUID.randomUUID();
        SseEmitter failedEmitter = mock(SseEmitter.class);
        SseEmitter healthyEmitter = mock(SseEmitter.class);

        queueSseEmitterRegistry.register(sessionUuid, failedEmitter);
        queueSseEmitterRegistry.register(sessionUuid, healthyEmitter);

        doThrow(new IOException("connection closed"))
                .when(failedEmitter)
                .send(any(SseEmitter.SseEventBuilder.class));

        QueueStatusResponse status = new QueueStatusResponse(
                sessionUuid,
                1L,
                1L,
                0L,
                QueueSessionStatus.READY
        );

        queueSseEmitterRegistry.send(sessionUuid, status);

        verify(failedEmitter).completeWithError(any(IOException.class));
        verify(healthyEmitter, times(1))
                .send(any(SseEmitter.SseEventBuilder.class));

        queueSseEmitterRegistry.send(sessionUuid, status);

        verify(failedEmitter, times(1))
                .send(any(SseEmitter.SseEventBuilder.class));
        verify(healthyEmitter, times(2))
                .send(any(SseEmitter.SseEventBuilder.class));
    }

    @Test
    @DisplayName("SSE timeout은 emitter를 다시 완료하지 않고 registry에서만 제거한다")
    void timeoutRemovesEmitterWithoutCompletingItAgain() throws Exception {
        UUID sessionUuid = UUID.randomUUID();
        SseEmitter emitter = mock(SseEmitter.class);
        queueSseEmitterRegistry.register(sessionUuid, emitter);

        var timeoutCallback = org.mockito.ArgumentCaptor.forClass(Runnable.class);
        verify(emitter).onTimeout(timeoutCallback.capture());

        timeoutCallback.getValue().run();

        verify(emitter, never()).complete();

        queueSseEmitterRegistry.send(sessionUuid, new QueueStatusResponse(
                sessionUuid, 1L, 1L, 0L, QueueSessionStatus.WAITING
        ));

        verify(emitter, never()).send(any(SseEmitter.SseEventBuilder.class));
    }

    @Test
    @DisplayName("다수 SSE 연결이 timeout으로 끝나도 모든 emitter를 정리하고 오류 전송을 하지 않는다")
    void timeoutCleansUpAllAcceptedEmittersWithoutSendingOrCompletingAgain() throws Exception {
        UUID sessionUuid = UUID.randomUUID();
        List<SseEmitter> emitters = new ArrayList<>();
        List<org.mockito.ArgumentCaptor<Runnable>> timeoutCallbacks = new ArrayList<>();

        // 30분짜리 실제 연결을 만들지 않고, 동시 수용된 연결들의 timeout 콜백을 즉시 재현한다.
        for (int index = 0; index < 100; index++) {
            SseEmitter emitter = mock(SseEmitter.class);
            var timeoutCallback = org.mockito.ArgumentCaptor.forClass(Runnable.class);
            queueSseEmitterRegistry.register(sessionUuid, emitter);
            verify(emitter).onTimeout(timeoutCallback.capture());
            emitters.add(emitter);
            timeoutCallbacks.add(timeoutCallback);
        }

        timeoutCallbacks.forEach(callback -> callback.getValue().run());

        queueSseEmitterRegistry.send(sessionUuid, new QueueStatusResponse(
                sessionUuid, 1L, 100L, 20L, QueueSessionStatus.WAITING
        ));

        for (SseEmitter emitter : emitters) {
            verify(emitter, never()).complete();
            verify(emitter, never()).send(any(SseEmitter.SseEventBuilder.class));
        }
    }
}
