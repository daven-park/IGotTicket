package com.ticketing.backend.domain.aggregator.repository;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Collection;
import java.util.List;

public interface ExternalConcertRepository extends JpaRepository<ExternalConcert, Long> {

    String WINDOW_FILTER = """
            FROM external_concerts
            WHERE source = COALESCE(:source, source)
              AND start_date BETWEEN COALESCE(:startFrom, start_date) AND COALESCE(:startTo, start_date)
            """;

    List<ExternalConcert> findBySourceAndExternalIdIn(ConcertSource source, Collection<String> externalIds);

    // Bind a PostgreSQL bigint offset directly when JPA cannot represent the requested position.
    @Query(value = "SELECT * " + WINDOW_FILTER + "ORDER BY start_date, id LIMIT :size OFFSET :offset",
            nativeQuery = true)
    List<ExternalConcert> findWindow(String source, LocalDate startFrom, LocalDate startTo, long offset, int size);

    @Query(value = "SELECT COUNT(*) " + WINDOW_FILTER, nativeQuery = true)
    long countWindow(String source, LocalDate startFrom, LocalDate startTo);

    Page<ExternalConcert> findBySource(ConcertSource source, Pageable pageable);

    @Query("""
            SELECT concert.source AS source, MAX(concert.lastSeenAt) AS lastSeenAt
            FROM ExternalConcert concert
            GROUP BY concert.source
            """)
    List<SourceLastSeen> findLastSeenBySource();

    interface SourceLastSeen {
        ConcertSource getSource();

        LocalDateTime getLastSeenAt();
    }
}
