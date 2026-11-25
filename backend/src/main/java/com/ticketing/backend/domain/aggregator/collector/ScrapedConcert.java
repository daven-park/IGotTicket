package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;

import java.time.LocalDate;
import java.util.Optional;

/** One normalized listing produced by a collector. */
public record ScrapedConcert(
        ConcertSource source,
        String externalId,
        String title,
        String venue,
        LocalDate startDate,
        LocalDate endDate,
        String posterUrl,
        String detailUrl
) {
    private static final int MAX_EXTERNAL_ID = 50;
    private static final int MAX_TITLE = 300;
    private static final int MAX_VENUE = 200;
    private static final int MAX_URL = 500;

    /**
     * Normalizes raw site values (AGG-03b). Returns empty when a required value is missing,
     * a value is longer than its column, or the period cannot be parsed.
     */
    public static Optional<ScrapedConcert> of(ConcertSource source, String externalId, String title,
                                              String venue, String periodText, String posterUrl,
                                              String detailUrl) {
        String id = clean(externalId);
        String name = clean(title);
        String place = clean(venue);
        String poster = clean(posterUrl);
        String detail = clean(detailUrl);

        if (id == null || name == null || detail == null) {
            return Optional.empty();
        }
        if (tooLong(id, MAX_EXTERNAL_ID) || tooLong(name, MAX_TITLE) || tooLong(place, MAX_VENUE)
                || tooLong(poster, MAX_URL) || tooLong(detail, MAX_URL)) {
            return Optional.empty();
        }
        return PerformancePeriod.parse(periodText).map(period -> new ScrapedConcert(
                source, id, name, place, period.startDate(), period.endDate(), poster, detail));
    }

    private static String clean(String value) {
        if (value == null) {
            return null;
        }
        String stripped = value.strip();
        return stripped.isEmpty() ? null : stripped;
    }

    private static boolean tooLong(String value, int maxLength) {
        return value != null && value.length() > maxLength;
    }
}
