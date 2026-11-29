package com.ticketing.backend.global.observability;

import com.ticketing.backend.domain.booking.repository.BookingRepository;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Component;

import java.time.Instant;

@Component
@ConditionalOnProperty(name = "ticketing.monitoring.seat-consistency.enabled", havingValue = "true")
public class SeatConsistencyMonitor {
    private final BookingRepository bookings;
    private final TicketingMetrics metrics;

    public SeatConsistencyMonitor(BookingRepository bookings, TicketingMetrics metrics) {
        this.bookings = bookings;
        this.metrics = metrics;
        metrics.bookingSeatConsistencyEnabled();
    }

    @Bean(defaultCandidate = false)
    static ThreadPoolTaskScheduler seatConsistencyScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setThreadNamePrefix("seat-consistency-");
        return scheduler;
    }

    @Scheduled(scheduler = "seatConsistencyScheduler", initialDelay = 5000, fixedDelay = 60000)
    public void sample() {
        metrics.bookingSeatConsistencySample(bookings.countInconsistentSeats(), Instant.now());
    }
}
