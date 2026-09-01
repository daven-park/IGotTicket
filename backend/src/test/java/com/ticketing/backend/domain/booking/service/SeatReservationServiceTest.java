package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.global.exception.ReservationUnavailableException;
import com.ticketing.backend.global.observability.TicketingMetrics;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

import java.time.Duration;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class SeatReservationServiceTest {

    @Mock
    private StringRedisTemplate redisTemplate;

    @Mock
    private TicketingMetrics metrics;

    @Test
    void usesRequestUniquePendingOwnerForEachReservation() {
        SeatReservationService service = service();
        doReturn(1L).when(redisTemplate)
                .execute(any(RedisScript.class), anyList(), any(Object[].class));

        SeatReservationService.Reservation first = service.tryReserve(7L, 1L);
        SeatReservationService.Reservation second = service.tryReserve(8L, 1L);

        assertThat(first.pendingValue()).startsWith("PENDING:1:");
        assertThat(second.pendingValue()).startsWith("PENDING:1:");
        assertThat(first.pendingValue()).isNotEqualTo(second.pendingValue());
    }

    @Test
    void timeoutAttemptsCompareAndDeleteWithTheSameRequestOwner() {
        SeatReservationService service = service();
        doThrow(new QueryTimeoutException("Redis command timed out"))
                .doReturn(1L)
                .when(redisTemplate)
                .execute(any(RedisScript.class), anyList(), any(Object[].class));

        assertThrows(ReservationUnavailableException.class, () -> service.tryReserve(7L, 1L));

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<String>> keys = ArgumentCaptor.forClass(List.class);
        ArgumentCaptor<Object[]> arguments = ArgumentCaptor.forClass(Object[].class);
        verify(redisTemplate, org.mockito.Mockito.times(2))
                .execute(any(RedisScript.class), keys.capture(), arguments.capture());

        String acquireOwner = String.valueOf(arguments.getAllValues().get(0)[0]);
        String cleanupOwner = String.valueOf(arguments.getAllValues().get(1)[0]);
        assertThat(keys.getAllValues()).containsOnly(List.of("booking:seat-reservation:7"));
        assertThat(cleanupOwner).isEqualTo(acquireOwner);
        assertThat(cleanupOwner).startsWith("PENDING:1:");
        verify(metrics).bookingReservation("unavailable");
        verify(metrics).bookingReservation("uncertain_released");
    }

    @Test
    void cleanupTimeoutFallsBackToPendingTtlWithoutReplacingAcquireFailure() {
        SeatReservationService service = service();
        doThrow(new QueryTimeoutException("acquire timed out"))
                .doThrow(new QueryTimeoutException("cleanup timed out"))
                .when(redisTemplate)
                .execute(any(RedisScript.class), anyList(), any(Object[].class));

        ReservationUnavailableException exception = assertThrows(
                ReservationUnavailableException.class,
                () -> service.tryReserve(7L, 1L)
        );

        assertThat(exception.getCause()).isInstanceOf(QueryTimeoutException.class);
        assertThat(exception.getCause().getSuppressed()).hasSize(1);
        verify(metrics).bookingReservation("uncertain_cleanup_failed");
    }

    private SeatReservationService service() {
        return new SeatReservationService(redisTemplate, metrics, Duration.ofSeconds(90));
    }
}
