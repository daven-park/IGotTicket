package com.ticketing.backend.domain.real.bot;

import com.ticketing.backend.domain.booking.service.BookingService;
import com.ticketing.backend.domain.queue.dto.QueueEnterResponse;
import com.ticketing.backend.domain.queue.dto.QueueExitRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.global.exception.BookingConflictException;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.SetOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@DisplayName("UIR-REAL-04")
class RealBotSimulatorFailureTest {

    private static final Instant OPEN_AT = Instant.parse("2026-12-12T00:00:00Z");
    private static final long ROOM = 1L;
    private static final long CONCERT = 2L;

    private final RealBotRoomStore store = mock(RealBotRoomStore.class);
    private final QueueService queue = mock(QueueService.class);
    private final BookingService booking = mock(BookingService.class);
    private final StringRedisTemplate redis = mock(StringRedisTemplate.class);
    private final SimpleMeterRegistry metrics = new SimpleMeterRegistry();
    private final RealBotSimulator simulator = new RealBotSimulator(store, queue, booking, redis, metrics);

    @Test
    @DisplayName("UIR-REAL-04 discovery and queue entry recover without duplicating a click")
    void discoveryAndEntry_retryAtNextDeadline() {
        var room = new RealBotRoomStore.Room(ROOM, CONCERT, 1, 1, 42L, OPEN_AT);
        Instant due = OPEN_AT.plusSeconds(100);
        when(store.findStartingRooms(any())).thenThrow(new IllegalStateException()).thenReturn(List.of(room));
        when(store.findState(eq(ROOM), any())).thenReturn(new RealBotRoomStore.State(true, 1));
        when(store.findBotIds(1)).thenReturn(List.of(11L));
        when(queue.enterBot(11L, CONCERT)).thenThrow(new IllegalStateException()).thenReturn(waiting());

        assertThat(simulator.tick(due)).isEqualTo(due.plusSeconds(1));
        verifyNoInteractions(queue);
        assertThat(simulator.tick(due.plusSeconds(1))).isEqualTo(due.plusSeconds(2));
        simulator.tick(due.plusMillis(1500));
        verify(queue).enterBot(11L, CONCERT);

        simulator.tick(due.plusSeconds(2));
        verify(queue, times(2)).enterBot(11L, CONCERT);
        assertThat(events("entered")).isEqualTo(1);
        assertThat(events("error")).isEqualTo(2);
    }

    @Test
    @DisplayName("UIR-REAL-04 failed one-shot bookings release their queue slots")
    void bookingFailures_releaseSlotsWithoutRetry() {
        var room = new RealBotRoomStore.Room(ROOM, CONCERT, 2, 3, 42L, OPEN_AT);
        when(store.findStartingRooms(any())).thenReturn(List.of(room));
        when(store.findState(eq(ROOM), any())).thenReturn(new RealBotRoomStore.State(true, 2));
        when(store.findBotIds(2)).thenReturn(List.of(11L, 12L));
        when(store.findAvailableSeats(CONCERT)).thenReturn(List.of(21L, 22L));
        var first = waiting();
        var second = waiting();
        var synthetic = waiting();
        when(queue.enterBot(11L, CONCERT)).thenReturn(first);
        when(queue.enterBot(12L, CONCERT)).thenReturn(second);
        when(queue.enterBot(-3L, CONCERT)).thenReturn(synthetic);
        SetOperations<String, String> active = mock();
        when(redis.opsForSet()).thenReturn(active);
        when(active.members(QueueRedisKeys.active(CONCERT))).thenReturn(Set.of(
                first.uuid().toString(), second.uuid().toString(), synthetic.uuid().toString()));
        when(booking.createBotBooking(eq(11L), any())).thenThrow(new BookingConflictException("Seat taken"));
        when(booking.createBotBooking(eq(12L), any())).thenThrow(new IllegalStateException());
        doThrow(new IllegalStateException(), new EntityNotFoundException())
                .when(queue).exit(any(), eq(new QueueExitRequest(first.uuid())));

        Instant due = OPEN_AT.plusSeconds(100);
        simulator.tick(due);
        simulator.tick(due.plusMillis(100));
        simulator.tick(due.plusMillis(1200));

        verify(booking, times(2)).createBotBooking(any(), any());
        verify(queue, times(2)).exit(any(), eq(new QueueExitRequest(first.uuid())));
        verify(queue).exit(any(), eq(new QueueExitRequest(second.uuid())));
        assertThat(events("conflict")).isEqualTo(1);
        assertThat(events("error")).isEqualTo(2);
        assertThat(events("left")).isEqualTo(1);
    }

    @Test
    @DisplayName("UIR-REAL-04 booking waits for READY and available seats and stops on closure")
    void readinessAndInventory_gateOneShotBookings() {
        var room = new RealBotRoomStore.Room(ROOM, CONCERT, 2, 2, 42L, OPEN_AT);
        var open = new AtomicBoolean(true);
        when(store.findStartingRooms(any())).thenReturn(List.of(room));
        when(store.findState(eq(ROOM), any())).thenAnswer(call -> new RealBotRoomStore.State(open.get(), 2));
        when(store.findBotIds(2)).thenReturn(List.of(11L, 12L));
        when(store.findAvailableSeats(CONCERT)).thenReturn(List.of()).thenReturn(List.of(21L, 22L));
        var first = waiting();
        var second = waiting();
        when(queue.enterBot(11L, CONCERT)).thenReturn(first);
        when(queue.enterBot(12L, CONCERT)).thenReturn(second);
        SetOperations<String, String> active = mock();
        when(redis.opsForSet()).thenReturn(active);
        when(active.members(QueueRedisKeys.active(CONCERT)))
                .thenReturn(null)
                .thenReturn(Set.of())
                .thenReturn(Set.of(second.uuid().toString()))
                .thenReturn(Set.of(first.uuid().toString(), second.uuid().toString()));
        when(booking.createBotBooking(eq(11L), any())).thenAnswer(call -> {
            open.set(false);
            throw new BookingConflictException("Owner confirmed concurrently");
        });

        Instant due = OPEN_AT.plusSeconds(100);
        simulator.tick(due);
        simulator.tick(due.plusMillis(10));
        simulator.tick(due.plusMillis(20));
        simulator.tick(due.plusMillis(200));
        simulator.tick(due.plusMillis(400));
        verifyNoInteractions(booking);

        simulator.tick(due.plusMillis(600));
        simulator.tick(due.plusMillis(800));

        verify(booking).createBotBooking(eq(11L), any());
        verify(booking, times(1)).createBotBooking(any(), any());
        verify(queue).exit(any(), eq(new QueueExitRequest(first.uuid())));
        verify(queue).exit(any(), eq(new QueueExitRequest(second.uuid())));
    }

    private QueueEnterResponse waiting() {
        return new QueueEnterResponse(UUID.randomUUID(), 1L, 1L, 1L, QueueSessionStatus.WAITING,
                false, true, "real-bot");
    }

    private double events(String outcome) {
        return metrics.get("ticketing.real.bot.events").tag("outcome", outcome).counter().count();
    }
}
