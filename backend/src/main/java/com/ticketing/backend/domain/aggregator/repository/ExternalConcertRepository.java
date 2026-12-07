package com.ticketing.backend.domain.aggregator.repository;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.util.Collection;
import java.util.List;

public interface ExternalConcertRepository extends JpaRepository<ExternalConcert, Long> {

    List<ExternalConcert> findBySourceAndExternalIdIn(ConcertSource source, Collection<String> externalIds);

    // Bind a PostgreSQL bigint offset directly when JPA cannot represent the requested position.
    @Query(value = """
            SELECT * FROM external_concerts
            WHERE source = COALESCE(:source, source)
            ORDER BY start_date, id LIMIT :size OFFSET :offset
            """, nativeQuery = true)
    List<ExternalConcert> findWindow(String source, long offset, int size);

    long countBySource(ConcertSource source);

    Page<ExternalConcert> findBySource(ConcertSource source, Pageable pageable);
}
