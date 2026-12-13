package com.ticketing.backend.domain.aggregator.scheduler;

import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties.SourceSettings;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.service.ConcertAggregationService;
import net.javacrumbs.shedlock.core.LockConfiguration;
import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.SmartLifecycle;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.scheduling.support.CronTrigger;
import org.springframework.stereotype.Component;

import java.time.Clock;
import java.time.ZoneId;
import java.util.Map;

/**
 * Runs each configured source on its own cron, on a dedicated thread pool (AGG-11).
 *
 * <p>This deliberately avoids {@code @Scheduled}: Spring's shared scheduler has one thread by default and
 * QueueAdmissionScheduler runs on it every second, so a slow ticket site would delay queue admission.
 * The pool is also not registered as a TaskScheduler bean, because that would replace Spring's default
 * scheduler for every other {@code @Scheduled} method.
 *
 * <p>Each run holds the ShedLock lock {@code concert-aggregation-<SOURCE>} (AGG-12). lockAtLeastFor keeps a
 * fast run from being repeated by a pod whose clock is slightly behind, because every pod wakes on the same cron.
 */
@Component
@ConditionalOnProperty(prefix = "concert-aggregator", name = "enabled", havingValue = "true")
@ConditionalOnProperty(name = "spring.task.scheduling.enabled", havingValue = "true", matchIfMissing = true)
public class ConcertAggregationScheduler implements SmartLifecycle {

    static final ZoneId ZONE = ZoneId.of("Asia/Seoul");
    private static final String LOCK_PREFIX = "concert-aggregation-";
    private static final String THREAD_NAME_PREFIX = "concert-aggregation-";

    private final ConcertAggregationService aggregationService;
    private final LockingTaskExecutor lockingExecutor;
    private final ConcertAggregatorProperties properties;
    private final Clock clock;
    private final ThreadPoolTaskScheduler taskScheduler;
    private volatile boolean running;

    @Autowired
    public ConcertAggregationScheduler(ConcertAggregationService aggregationService,
                                       LockingTaskExecutor lockingExecutor,
                                       ConcertAggregatorProperties properties,
                                       @Qualifier("aggregatorClock") Clock clock) {
        this(aggregationService, lockingExecutor, properties, clock,
                createTaskScheduler(properties.sources().size()));
    }

    ConcertAggregationScheduler(ConcertAggregationService aggregationService,
                                LockingTaskExecutor lockingExecutor,
                                ConcertAggregatorProperties properties,
                                Clock clock,
                                ThreadPoolTaskScheduler taskScheduler) {
        this.aggregationService = aggregationService;
        this.lockingExecutor = lockingExecutor;
        this.properties = properties;
        this.clock = clock;
        this.taskScheduler = taskScheduler;
    }

    /** One thread per source, so one slow site does not hold back another. */
    static ThreadPoolTaskScheduler createTaskScheduler(int sourceCount) {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(Math.max(1, sourceCount));
        scheduler.setThreadNamePrefix(THREAD_NAME_PREFIX);
        return scheduler;
    }

    /** Runs one source if no other pod holds its lock; otherwise does nothing. */
    public void collect(ConcertSource source) {
        LockConfiguration lock = new LockConfiguration(
                clock.instant(), LOCK_PREFIX + source.name(), properties.lockAtMostFor(), ConcertAggregatorProperties.MIN_LOCK_HOLD);
        Runnable collection = () -> aggregationService.run(source);
        lockingExecutor.executeWithLock(collection, lock);
    }

    @Override
    public void start() {
        taskScheduler.initialize();
        for (Map.Entry<ConcertSource, SourceSettings> entry : properties.sources().entrySet()) {
            String cron = entry.getValue().cron();
            if (cron == null || Scheduled.CRON_DISABLED.equals(cron)) {
                continue;
            }
            ConcertSource source = entry.getKey();
            taskScheduler.schedule(() -> collect(source), new CronTrigger(cron, ZONE));
        }
        running = true;
    }

    @Override
    public void stop() {
        taskScheduler.shutdown();
        running = false;
    }

    @Override
    public boolean isRunning() {
        return running;
    }
}
