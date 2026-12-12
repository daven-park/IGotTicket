package com.ticketing.backend.domain.real.bot;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.SmartLifecycle;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Component;

import java.time.Clock;
import java.time.Instant;

@Component
@ConditionalOnProperty(name = {"real.bot.enabled", "spring.task.scheduling.enabled"}, havingValue = "true", matchIfMissing = true)
class RealBotScheduler implements SmartLifecycle {

    private final RealBotSimulator simulator;
    private final Clock clock;
    private final ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
    private Instant nextTick;
    private volatile boolean running;

    RealBotScheduler(RealBotSimulator simulator, @Qualifier("realClock") Clock clock) {
        this.simulator = simulator;
        this.clock = clock;
    }

    @Override
    public void start() {
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("real-bot-");
        scheduler.setClock(clock);
        scheduler.initialize();
        nextTick = clock.instant();
        scheduler.schedule(this::tick, context -> nextTick);
        running = true;
    }

    @Override
    public void stop() {
        scheduler.destroy();
        running = false;
    }

    private void tick() {
        Instant now = clock.instant();
        nextTick = now.plusSeconds(1);
        nextTick = simulator.tick(now);
    }

    @Override
    public boolean isRunning() {
        return running;
    }
}
