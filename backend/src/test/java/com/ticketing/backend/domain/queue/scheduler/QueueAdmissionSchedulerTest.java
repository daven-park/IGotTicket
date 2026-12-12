package com.ticketing.backend.domain.queue.scheduler;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.service.QueueLimits;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import com.ticketing.backend.domain.real.RealModeTestSupport;
import com.ticketing.backend.global.observability.TicketingMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.ArgumentMatchers;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class QueueAdmissionSchedulerTest {
    @Test
    void obs21HeartbeatMovesOnlyOnASuccessfulEnabledTick() {
        ConcertRepository concerts = mock(ConcertRepository.class);
        var registry = new SimpleMeterRegistry();
        QueueAdmissionScheduler scheduler = new QueueAdmissionScheduler(
                mock(QueueProperties.class), concerts, mock(StringRedisTemplate.class),
                mock(QueueSseEmitterRegistry.class), new TicketingMetrics(registry, concerts));
        var lastSuccess = registry.get("queue.scheduler.last.success.timestamp.seconds").gauge();
        scheduler.publishSchedulerSetting();
        scheduler.scheduledProcessQueues();
        assertThat(lastSuccess.value()).isZero();
        verifyNoInteractions(concerts);

        ReflectionTestUtils.setField(scheduler, "schedulerEnabled", true);
        scheduler.publishSchedulerSetting();
        when(concerts.findQueueEligibleConcerts(null)).thenReturn(List.of()).thenThrow(new IllegalStateException());
        scheduler.scheduledProcessQueues();
        double timestamp = lastSuccess.value();
        assertThat(timestamp).isPositive();
        assertThat(registry.get("queue.scheduler.enabled").gauge().value()).isEqualTo(1);
        assertThatThrownBy(scheduler::scheduledProcessQueues).isInstanceOf(IllegalStateException.class);
        assertThat(lastSuccess.value()).isEqualTo(timestamp);
    }

    @Test
    @DisplayName("UIR-REAL-05 실전 공연의 초당 입장에 실전 설정을 적용한다")
    void realConcertUsesRealRate() {
        assertThat(admissionLimits(ConcertKind.REAL).get(1)).isEqualTo("200");
    }

    @Test
    @DisplayName("UIR-REAL-05 실전 공연은 전역 정원과 별도로 실전 동시 입장 정원을 적용한다")
    void realConcertUsesRealCapacity() {
        assertThat(admissionLimits(ConcertKind.REAL).getFirst()).isEqualTo("200");
    }

    @Test
    @DisplayName("UIR-REAL-05 일반 공연은 전역 입장 속도와 정원 제한을 유지한다")
    void normalConcertUsesGlobalLimits() {
        assertThat(admissionLimits(ConcertKind.NORMAL)).containsExactly("50", "5");
    }

    @Test
    @DisplayName("REAL queue limits reject nonpositive capacity and admission rate")
    void realQueueLimits_nonpositiveValues_areRejected() {
        var globals = new QueueProperties(50, 5, 60, 1000, 5000, 60, 60, 60);
        assertThatThrownBy(() -> new QueueLimits(globals, 0, 200)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> new QueueLimits(globals, 200, 0)).isInstanceOf(IllegalArgumentException.class);
    }

    @Nested
    @DisplayName("UIR-REAL-05")
    class ConcertSelection extends RealModeTestSupport {
        @Autowired
        private ConcertRepository concerts;

        @Test
        @DisplayName("UIR-REAL-05 skips concerts of closed real rooms")
        void processQueues_skipsClosedRealRooms() throws Exception {
            long normal = concerts.save(Concert.builder().title("Normal concert").artist("Artist").venue("Venue")
                    .concertDate(LocalDateTime.of(2026, 1, 1, 19, 0)).build()).getId();
            long waiting = createRoom(createUser("waiting@example.test")).get("concertId").asLong();
            long open = createRoom(createUser("open@example.test")).get("concertId").asLong();
            long closed = createRoom(createUser("closed@example.test")).get("concertId").asLong();
            db.update("UPDATE real_rooms SET status = 'OPEN' WHERE concert_id = ?", open);
            db.update("UPDATE real_rooms SET status = 'CLOSED' WHERE concert_id = ?", closed);
            var redis = mock(StringRedisTemplate.class, RETURNS_DEEP_STUBS);
            var metrics = mock(TicketingMetrics.class);
            var properties = new QueueProperties(50, 5, 60, 1000, 5000, 60, 60, 60);
            var scheduler = new QueueAdmissionScheduler(
                    properties, concerts, redis, mock(QueueSseEmitterRegistry.class), metrics);

            scheduler.processQueues();

            verify(redis, never()).execute(ArgumentMatchers.<RedisScript<List<?>>>any(),
                    argThat(keys -> keys.contains(QueueRedisKeys.admissionRateWindow(closed))),
                    anyString(), anyString(), anyString(), anyString(), eq("queue:session:"));
            verify(metrics, never()).updateQueueSnapshot(closed, ConcertKind.REAL, 0, 0, 0);
            for (long included : List.of(normal, waiting, open)) {
                verify(redis).execute(ArgumentMatchers.<RedisScript<List<?>>>any(),
                        argThat(keys -> keys.contains(QueueRedisKeys.admissionRateWindow(included))),
                        anyString(), anyString(), anyString(), anyString(), eq("queue:session:"));
                verify(metrics).updateQueueSnapshot(included,
                        included == normal ? ConcertKind.NORMAL : ConcertKind.REAL, 0, 0, 0);
            }
        }
    }

    private List<String> admissionLimits(ConcertKind kind) {
        var concert = mock(Concert.class);
        when(concert.getId()).thenReturn(91L);
        when(concert.getKind()).thenReturn(kind);
        var concerts = mock(ConcertRepository.class);
        when(concerts.findQueueEligibleConcerts(null)).thenReturn(List.of(concert));
        var redis = mock(StringRedisTemplate.class, RETURNS_DEEP_STUBS);
        var properties = new QueueProperties(50, 5, 60, 1000, 5000, 60, 60, 60);
        var scheduler = new QueueAdmissionScheduler(
                properties, concerts, redis, mock(QueueSseEmitterRegistry.class), mock(TicketingMetrics.class));

        scheduler.processQueues();

        var args = ArgumentCaptor.forClass(String.class);
        verify(redis).execute(ArgumentMatchers.<RedisScript<List<?>>>any(),
                argThat(keys -> keys.contains(QueueRedisKeys.admissionRateWindow(91L))),
                args.capture(), args.capture(), anyString(), anyString(), eq("queue:session:"));
        return args.getAllValues();
    }
}
