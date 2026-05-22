package com.ticketing.backend.domain.concert.repository;

import com.ticketing.backend.domain.concert.entity.Concert;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface ConcertRepository extends JpaRepository<Concert, Long> {
    Page<Concert> findByTitleContainingIgnoreCaseOrArtistContainingIgnoreCase(
            String titleKeyword,
            String artistKeyword,
            Pageable pageable
    );
}

