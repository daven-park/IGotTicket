package com.ticketing.backend.domain.aggregator.entity;

/**
 * Where a concert listing comes from. INTERNAL marks this service's own bookable concerts
 * and is never stored in external_concerts.
 */
public enum ConcertSource {
    NOL_TICKET,
    INTERPARK,
    MELON_TICKET,
    YES24,
    INTERNAL
}
