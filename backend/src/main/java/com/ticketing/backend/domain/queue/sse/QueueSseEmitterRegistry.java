package com.ticketing.backend.domain.queue.sse;

import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

@Slf4j
@Component
public class QueueSseEmitterRegistry {

    private final Map<UUID, Set<SseEmitter>> emitters = new ConcurrentHashMap<>();


    public void register(UUID uuid, SseEmitter emitter) {
        emitters.computeIfAbsent(uuid, k -> ConcurrentHashMap.newKeySet()).add(emitter);

        emitter.onCompletion(() -> {
            log.info("SSE completed: {}", uuid);
            // 수정: Map의 값은 SseEmitter가 아니라 Set이므로, 연결 하나만 제거해야 한다.
            remove(uuid, emitter);
        });

        emitter.onTimeout(() -> {
            log.info("SSE timeout: {}", uuid);
            // Servlet container가 timeout 완료를 이미 처리한다. 여기서 complete()를
            // 다시 호출하면 committed SSE response의 ASYNC dispatch가 한 번 더 발생해
            // Security filter가 AccessDeniedException을 기록할 수 있다.
            // timeout 난 연결만 registry에서 제거한다.
            remove(uuid, emitter);
        });

        emitter.onError((e) -> {
            log.warn("SSE Error: {}, {}", uuid, e.getMessage());
            remove(uuid, emitter);
        });
    }

    public void send(UUID uuid, QueueStatusResponse status){
        Set<SseEmitter> sessionEmitters = emitters.get(uuid);
        if (sessionEmitters == null || sessionEmitters.isEmpty()) {
            log.debug("No active emitter for queue session: {}", uuid);
            return;
        }

        for (SseEmitter emitter : sessionEmitters) {
            try {
                emitter.send(SseEmitter.event().data(status));
            } catch (IOException | IllegalStateException e) {
                // 전송 실패 = 죽은 커넥션으로 간주하고 정리
                emitter.completeWithError(e);
                remove(uuid, emitter);
            }
        }
    }

    public void complete(UUID uuid) {
        Set<SseEmitter> sessionEmitters = emitters.remove(uuid);

        if (sessionEmitters == null) {
            return;
        }

        sessionEmitters.forEach(SseEmitter::complete);
    }

    private void remove(UUID uuid, SseEmitter emitter) {
        Set<SseEmitter> sessionEmitters = emitters.get(uuid);
        if (sessionEmitters == null) {
            return;
        }
        sessionEmitters.remove(emitter);
        if (sessionEmitters.isEmpty()) {
            emitters.remove(uuid, sessionEmitters);
        }
    }

}
