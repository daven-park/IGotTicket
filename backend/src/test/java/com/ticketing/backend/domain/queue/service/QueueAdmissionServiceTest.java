package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import com.ticketing.backend.global.observability.TicketingMetrics;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.data.redis.core.script.RedisScript;

import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class QueueAdmissionServiceTest {
    @Mock StringRedisTemplate redis;
    @Mock ValueOperations<String, String> values;
    @Mock TicketingMetrics metrics;

    private QueueAdmission admission() {
        return new QueueAdmission(UUID.randomUUID(), 1L, 7L, UUID.randomUUID().toString());
    }

    @Test
    void blankTokenDoesNotReadRedis() {
        QueueAdmissionService service = new QueueAdmissionService(redis, metrics);
        for (String token : new String[]{null, "", " "}) {
            assertThatThrownBy(() -> service.validate(token, 1L)).isInstanceOf(QueueAdmissionDeniedException.class);
        }
        verifyNoInteractions(redis, metrics);
    }

    @Test
    void missingAndCorruptSessionMappingsAreDeniedBeforeClaim() {
        when(redis.opsForValue()).thenReturn(values);
        when(values.get(anyString())).thenReturn(null, "not-a-uuid");
        QueueAdmissionService service = new QueueAdmissionService(redis, metrics);
        assertThatThrownBy(() -> service.validate(UUID.randomUUID().toString(), 1L))
                .isInstanceOf(QueueAdmissionDeniedException.class);
        assertThatThrownBy(() -> service.validate(UUID.randomUUID().toString(), 1L))
                .isInstanceOf(QueueAdmissionDeniedException.class);
        verify(redis, never()).execute(any(RedisScript.class), anyList(), any(Object[].class));
    }

    @Test
    void failedClaimResultsNeverCreateAdmission() {
        when(redis.opsForValue()).thenReturn(values);
        when(values.get(anyString())).thenReturn(UUID.randomUUID().toString());
        QueueAdmissionService service = new QueueAdmissionService(redis, metrics);
        for (String result : new String[]{null, "N", "F", "C", "unexpected"}) {
            doReturn(result).when(redis).execute(any(RedisScript.class), anyList(), any(Object[].class));
            assertThatThrownBy(() -> service.validate(UUID.randomUUID().toString(), 1L))
                    .isInstanceOf(QueueAdmissionDeniedException.class);
        }
        verify(metrics, times(2)).queueAdmission("denied");
        verify(metrics).queueAdmission("wrong_user");
        verify(metrics).queueAdmission("already_claimed");
        verify(metrics, never()).queueAdmission("claimed");
    }

    @Test
    void completionRequiresExactlyOneLuaTransition() {
        QueueAdmissionService service = new QueueAdmissionService(redis, metrics);
        for (Long result : new Long[]{null, 0L, 2L}) {
            doReturn(result).when(redis).execute(any(RedisScript.class), anyList(), any(Object[].class));
            assertThatThrownBy(() -> service.completeAdmission(admission())).isInstanceOf(IllegalStateException.class);
        }
        verify(metrics, times(3)).queueAdmission("complete_failed");
        verify(metrics, never()).queueAdmission("completed");
        verify(redis, never()).delete(anyString());
    }

    @Test
    void completionTimeoutDoesNotReleaseClaimOrReportSuccess() {
        QueueAdmission admission = admission();
        QueryTimeoutException failure = new QueryTimeoutException("test timeout");
        doThrow(failure).when(redis).execute(any(RedisScript.class), anyList(), any(Object[].class));
        assertThatThrownBy(() -> new QueueAdmissionService(redis, metrics).completeAdmission(admission)).isSameAs(failure);
        verify(redis, never()).delete(anyString());
        verifyNoInteractions(metrics);
    }

    @Test
    void releaseFailurePropagatesWithoutReportingReleased() {
        QueueAdmission admission = admission();
        QueryTimeoutException failure = new QueryTimeoutException("test timeout");
        when(redis.delete(QueueRedisKeys.admissionClaim(admission.token()))).thenThrow(failure);
        assertThatThrownBy(() -> new QueueAdmissionService(redis, metrics).releaseAdmissionClaim(admission)).isSameAs(failure);
        verifyNoInteractions(metrics);
    }

    @Test
    void successfulReleaseDeletesOnlyTheAdmissionClaim() {
        QueueAdmission admission = admission();
        new QueueAdmissionService(redis, metrics).releaseAdmissionClaim(admission);
        verify(redis).delete(QueueRedisKeys.admissionClaim(admission.token()));
        verifyNoMoreInteractions(redis);
        verify(metrics).queueAdmission("released");
    }
}
