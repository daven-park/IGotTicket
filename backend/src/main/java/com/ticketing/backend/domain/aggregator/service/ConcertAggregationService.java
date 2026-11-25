package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.collector.ConcertSourceCollector;
import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties.SourceSettings;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Runs one source: collect, then sync. A failing source ends as FAILED without touching the DB,
 * so existing rows stay as they were (AGG-02, AGG-10).
 */
@Slf4j
@Service
public class ConcertAggregationService {

    private final Map<ConcertSource, ConcertSourceCollector> collectors;
    private final ExternalConcertSyncService syncService;
    private final ConcertAggregatorProperties properties;

    public ConcertAggregationService(List<ConcertSourceCollector> collectors,
                                     ExternalConcertSyncService syncService,
                                     ConcertAggregatorProperties properties) {
        this.collectors = indexBySource(collectors);
        this.syncService = syncService;
        this.properties = properties;
    }

    public AggregationResult run(ConcertSource source) {
        ConcertSourceCollector collector = collectors.get(source);
        if (collector == null) {
            return report(AggregationResult.notSynced(source, AggregationOutcome.SKIPPED_NO_COLLECTOR));
        }
        Optional<SourceSettings> settings = properties.settingsFor(source).filter(SourceSettings::enabled);
        if (settings.isEmpty()) {
            return report(AggregationResult.notSynced(source, AggregationOutcome.SKIPPED_DISABLED));
        }

        List<ScrapedConcert> scraped;
        try {
            scraped = collector.collect(settings.get().maxPages());
        } catch (RuntimeException e) {
            // Only the exception type is logged: messages and causes can carry URLs or response text.
            log.warn("concert aggregation source={} outcome={} error={}",
                    source, AggregationOutcome.FAILED, e.getClass().getSimpleName());
            return AggregationResult.notSynced(source, AggregationOutcome.FAILED);
        }
        if (scraped.isEmpty()) {
            return report(AggregationResult.notSynced(source, AggregationOutcome.FAILED_EMPTY));
        }

        SyncResult synced = syncService.sync(source, scraped);
        return report(new AggregationResult(
                source, AggregationOutcome.SUCCESS, scraped.size(), synced.inserted(), synced.updated()));
    }

    private static AggregationResult report(AggregationResult result) {
        String message = "concert aggregation source={} outcome={} collected={} inserted={} updated={}";
        Object[] values = {result.source(), result.outcome(), result.collected(), result.inserted(), result.updated()};
        if (result.outcome().isFailure()) {
            log.warn(message, values);
        } else {
            log.info(message, values);
        }
        return result;
    }

    private static Map<ConcertSource, ConcertSourceCollector> indexBySource(List<ConcertSourceCollector> collectors) {
        Map<ConcertSource, ConcertSourceCollector> index = new EnumMap<>(ConcertSource.class);
        for (ConcertSourceCollector collector : collectors) {
            if (index.putIfAbsent(collector.source(), collector) != null) {
                throw new IllegalStateException("출처마다 수집기는 하나여야 합니다: " + collector.source());
            }
        }
        return index;
    }
}
