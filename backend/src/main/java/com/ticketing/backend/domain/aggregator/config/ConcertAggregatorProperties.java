package com.ticketing.backend.domain.aggregator.config;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

import java.time.Duration;
import java.util.Map;
import java.util.Optional;

/** concert-aggregator.* settings. Holds no secrets. Keys under sources are kebab-case (melon-ticket, yes24). */
@ConfigurationProperties(prefix = "concert-aggregator")
public record ConcertAggregatorProperties(
        boolean enabled,
        @DefaultValue("VirtualRoomConcertAggregator/1.0") String userAgent,
        @DefaultValue("10s") Duration timeout,
        @DefaultValue("3s") Duration requestInterval,
        @DefaultValue("PT10M") Duration lockAtMostFor,
        Map<ConcertSource, SourceSettings> sources
) {
    /** Every pod wakes on the same cron, so a lock is held at least this long after a fast run. */
    public static final Duration MIN_LOCK_HOLD = Duration.ofMinutes(5);

    public ConcertAggregatorProperties {
        if (lockAtMostFor.compareTo(MIN_LOCK_HOLD) < 0) {
            throw new IllegalArgumentException("lock-at-most-for는 " + MIN_LOCK_HOLD + " 이상이어야 합니다.");
        }
        sources = sources == null ? Map.of() : Map.copyOf(sources);
    }

    public Optional<SourceSettings> settingsFor(ConcertSource source) {
        return Optional.ofNullable(sources.get(source));
    }

    public record SourceSettings(boolean enabled, String cron, @DefaultValue("3") int maxPages) {
        public SourceSettings {
            if (maxPages < 1) {
                throw new IllegalArgumentException("maxPages는 1 이상이어야 합니다.");
            }
        }
    }
}
