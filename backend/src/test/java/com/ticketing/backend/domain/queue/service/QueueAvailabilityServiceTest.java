package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.global.observability.TicketingMetrics;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

import java.util.Optional;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class QueueAvailabilityServiceTest {
    @Mock StringRedisTemplate redis;
    @Mock ConcertRepository concerts;
    @Mock TicketingMetrics metrics;

    private QueueAvailabilityService service() {
        return new QueueAvailabilityService(redis,
                new QueueProperties(10, 3, 60, 1000, 1000, 60, 60, 60), concerts, metrics);
    }

    @Test
    void missingConcertNeverReadsRedis() {
        when(concerts.findById(7L)).thenReturn(Optional.empty());
        assertThatThrownBy(() -> service().isQueueRequired(7L)).isInstanceOf(EntityNotFoundException.class);
        verifyNoInteractions(redis, metrics);
    }

    @Test
    void malformedAndMissingSnapshotsNeverReportAvailable() {
        when(concerts.findById(7L)).thenReturn(Optional.of(mock(Concert.class)));
        for (String snapshot : new String[]{null, "", "1", "-1:0", "1:invalid", "0:0:0"}) {
            doReturn(snapshot).when(redis).execute(any(RedisScript.class), anyList());
            assertThatThrownBy(() -> service().isQueueRequired(7L)).isInstanceOf(IllegalStateException.class);
        }
        verifyNoInteractions(metrics);
    }

    @Test
    void redisTimeoutPropagatesWithoutReportingAvailability() {
        when(concerts.findById(7L)).thenReturn(Optional.of(mock(Concert.class)));
        QueryTimeoutException failure = new QueryTimeoutException("test timeout");
        doThrow(failure).when(redis).execute(any(RedisScript.class), anyList());
        assertThatThrownBy(() -> service().isQueueRequired(7L)).isSameAs(failure);
        verifyNoInteractions(metrics);
    }

    @Test
    void snapshotsEnforceCapacityAndRoundWaitingEstimateUp() {
        when(concerts.findById(7L)).thenReturn(Optional.of(mock(Concert.class)));
        doReturn("9:0", "10:0", "0:4").when(redis).execute(any(RedisScript.class), anyList());
        QueueAvailabilityService service = service();
        assertThat(service.isQueueRequired(7L)).isFalse();
        assertThat(service.isQueueRequired(7L)).isTrue();
        assertThat(service.isQueueRequired(7L)).isTrue();
        verify(metrics).updateQueueSnapshot(7L, 9L, 0L, 0L);
        verify(metrics).updateQueueSnapshot(7L, 10L, 0L, 0L);
        verify(metrics).updateQueueSnapshot(7L, 0L, 4L, 2L);
    }
}
