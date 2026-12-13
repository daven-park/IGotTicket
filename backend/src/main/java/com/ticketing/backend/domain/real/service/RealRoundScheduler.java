package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.real.config.RealPublicProperties;
import net.javacrumbs.shedlock.core.LockConfiguration;
import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.SmartLifecycle;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Component;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

@Component
public class RealRoundScheduler implements SmartLifecycle {

    private static final String LOCK_NAME = "real-public-rounds";
    private final LockingTaskExecutor locks;
    private final RealRoundLifecycle rounds;
    private final Clock clock;
    private final long intervalSeconds;
    private final boolean publicEnabled;
    private final boolean schedulingEnabled;
    private final ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
    private volatile boolean running;

    RealRoundScheduler(LockingTaskExecutor locks, RealRoundLifecycle rounds, @Qualifier("realClock") Clock clock,
                       RealPublicProperties settings, @Value("${spring.task.scheduling.enabled:true}") boolean enabled) {
        this.locks = locks;
        this.rounds = rounds;
        this.clock = clock;
        this.intervalSeconds = Duration.ofMinutes(settings.intervalMinutes()).toSeconds();
        this.publicEnabled = settings.enabled();
        this.schedulingEnabled = enabled;
    }

    void tick(Instant now) {
        Runnable task = publicEnabled ? () -> refreshSlot(now) : () -> rounds.expire(now);
        locks.executeWithLock(task, new LockConfiguration(now, LOCK_NAME, Duration.ofMinutes(2), Duration.ZERO));
    }

    private void refreshSlot(Instant now) {
        Instant slot = Instant.ofEpochSecond(now.getEpochSecond()
                - Math.floorMod(now.getEpochSecond(), intervalSeconds));
        rounds.refresh(now, slot);
    }

    @Override
    public void start() {
        if (!schedulingEnabled || running) {
            return;
        }
        scheduler.setThreadNamePrefix("real-round-");
        scheduler.initialize();
        scheduler.scheduleWithFixedDelay(() -> tick(clock.instant()), Duration.ofSeconds(1));
        running = true;
    }

    @Override
    public void stop() {
        if (running) {
            scheduler.destroy();
            running = false;
        }
    }

    @Override
    public boolean isAutoStartup() {
        return schedulingEnabled;
    }

    @Override
    public boolean isRunning() {
        return running;
    }
}
