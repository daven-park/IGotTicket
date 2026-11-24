package com.ticketing.backend.domain.aggregator.scheduler;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.service.ConcertAggregationService;
import lombok.RequiredArgsConstructor;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * One scheduled method and one lock per source, so a failing or slow site never blocks another
 * (AGG-11, AGG-12). lockAtLeastFor keeps a fast run from being repeated by a pod whose clock is
 * slightly behind, because every pod wakes on the same cron.
 */
@Component
@ConditionalOnProperty(prefix = "concert-aggregator", name = "enabled", havingValue = "true")
@RequiredArgsConstructor
public class ConcertAggregationScheduler {

    private static final String ZONE = "Asia/Seoul";
    private static final String LOCK_AT_LEAST_FOR = "PT5M";
    private static final String LOCK_AT_MOST_FOR = "${concert-aggregator.lock-at-most-for:PT10M}";

    private final ConcertAggregationService aggregationService;

    @Scheduled(cron = "${concert-aggregator.sources.melon-ticket.cron}", zone = ZONE)
    @SchedulerLock(name = "concert-aggregation-MELON_TICKET",
            lockAtLeastFor = LOCK_AT_LEAST_FOR, lockAtMostFor = LOCK_AT_MOST_FOR)
    public void collectMelonTicket() {
        aggregationService.run(ConcertSource.MELON_TICKET);
    }

    @Scheduled(cron = "${concert-aggregator.sources.yes24.cron}", zone = ZONE)
    @SchedulerLock(name = "concert-aggregation-YES24",
            lockAtLeastFor = LOCK_AT_LEAST_FOR, lockAtMostFor = LOCK_AT_MOST_FOR)
    public void collectYes24() {
        aggregationService.run(ConcertSource.YES24);
    }
}
