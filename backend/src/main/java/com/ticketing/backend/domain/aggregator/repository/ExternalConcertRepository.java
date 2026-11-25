package com.ticketing.backend.domain.aggregator.repository;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Collection;
import java.util.List;

public interface ExternalConcertRepository extends JpaRepository<ExternalConcert, Long> {

    List<ExternalConcert> findBySourceAndExternalIdIn(ConcertSource source, Collection<String> externalIds);

    Page<ExternalConcert> findBySource(ConcertSource source, Pageable pageable);
}
