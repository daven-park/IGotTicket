package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import com.ticketing.backend.domain.aggregator.repository.ExternalConcertRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Upserts one source's collected listings by (source, externalId) (AGG-09).
 * Listings missing from this run are kept, so a partial or failed page never erases data.
 */
@Service
public class ExternalConcertSyncService {

    private final ExternalConcertRepository repository;
    private final Clock clock;

    // Qualified: the practice domain also defines a Clock bean.
    public ExternalConcertSyncService(ExternalConcertRepository repository,
                                      @Qualifier("aggregatorClock") Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public SyncResult sync(ConcertSource source, List<ScrapedConcert> concerts) {
        Map<String, ScrapedConcert> collected = firstPerExternalId(source, concerts);
        Map<String, ExternalConcert> stored = repository
                .findBySourceAndExternalIdIn(source, collected.keySet())
                .stream()
                .collect(Collectors.toMap(ExternalConcert::getExternalId, Function.identity()));
        LocalDateTime seenAt = LocalDateTime.now(clock);

        List<ExternalConcert> created = new ArrayList<>();
        for (ScrapedConcert scraped : collected.values()) {
            ExternalConcert existing = stored.get(scraped.externalId());
            if (existing == null) {
                created.add(ExternalConcert.create(scraped, seenAt));
            } else {
                existing.refresh(scraped, seenAt);
            }
        }
        repository.saveAll(created);
        return new SyncResult(created.size(), collected.size() - created.size());
    }

    private static Map<String, ScrapedConcert> firstPerExternalId(ConcertSource source,
                                                                  List<ScrapedConcert> concerts) {
        Map<String, ScrapedConcert> unique = new LinkedHashMap<>();
        for (ScrapedConcert concert : concerts) {
            if (concert.source() != source) {
                throw new IllegalArgumentException("동기화 출처와 다른 항목이 있습니다: " + concert.source());
            }
            unique.putIfAbsent(concert.externalId(), concert);
        }
        return unique;
    }
}
