package com.ticketing.backend.domain.queue.scheduler;

import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.sse.QueueSseEmitterRegistry;
import com.ticketing.backend.global.observability.TicketingMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class QueueAdmissionSchedulerTest {
    @Test
    void obs21HeartbeatMovesOnlyOnASuccessfulEnabledTick() {
        ConcertRepository concerts = mock(ConcertRepository.class);
        try (var registry = new SimpleMeterRegistry()) {
            QueueAdmissionScheduler scheduler = new QueueAdmissionScheduler(
                    mock(QueueProperties.class), concerts, mock(StringRedisTemplate.class),
                    mock(QueueSseEmitterRegistry.class), new TicketingMetrics(registry));
            var lastSuccess = registry.get("queue.scheduler.last.success.timestamp.seconds").gauge();
            scheduler.publishSchedulerSetting();
            scheduler.scheduledProcessQueues();
            assertThat(lastSuccess.value()).isZero();
            verifyNoInteractions(concerts);

            ReflectionTestUtils.setField(scheduler, "schedulerEnabled", true);
            scheduler.publishSchedulerSetting();
            when(concerts.findAll()).thenReturn(List.of()).thenThrow(new IllegalStateException());
            scheduler.scheduledProcessQueues();
            double timestamp = lastSuccess.value();
            assertThat(timestamp).isPositive();
            assertThat(registry.get("queue.scheduler.enabled").gauge().value()).isEqualTo(1);
            assertThatThrownBy(scheduler::scheduledProcessQueues).isInstanceOf(IllegalStateException.class);
            assertThat(lastSuccess.value()).isEqualTo(timestamp);
        }
    }
}
