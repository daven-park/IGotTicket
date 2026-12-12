package com.ticketing.backend.domain.concert.repository;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

public interface ConcertRepository extends JpaRepository<Concert, Long> {
    Page<Concert> findByKind(ConcertKind kind, Pageable pageable);

    // The scheduler passes null to select all eligible concerts in one query.
    @Query("""
            SELECT concert FROM Concert concert
            WHERE (:concertId IS NULL OR concert.id = :concertId)
              AND (concert.kind = com.ticketing.backend.domain.concert.entity.ConcertKind.NORMAL
                   OR (concert.kind = com.ticketing.backend.domain.concert.entity.ConcertKind.REAL
                       AND concert.id IN (
                           SELECT room.concertId FROM RealRoom room
                           WHERE room.status <> com.ticketing.backend.domain.real.entity.RealRoomStatus.CLOSED
                       )))
            """)
    List<Concert> findQueueEligibleConcerts(@Param("concertId") Long concertId);

    Page<Concert> findByKindAndTitleContainingIgnoreCaseOrKindAndArtistContainingIgnoreCase(
            ConcertKind titleKind,
            String titleKeyword,
            ConcertKind artistKind,
            String artistKeyword,
            Pageable pageable
    );

    @Modifying(flushAutomatically = true)
    @Transactional
    @Query(value = """
            UPDATE concerts
               SET available_seats = available_seats - 1,
                   status = CASE WHEN available_seats = 1 THEN 'SOLD_OUT' ELSE status END,
                   updated_at = CURRENT_TIMESTAMP
             WHERE id = :concertId
               AND status = 'AVAILABLE'
               AND available_seats > 0
            """, nativeQuery = true)
    int decreaseAvailableSeats(@Param("concertId") Long concertId);

    @Modifying(flushAutomatically = true)
    @Transactional
    @Query(value = """
            UPDATE concerts
               SET available_seats = available_seats + 1,
                   status = CASE WHEN status = 'SOLD_OUT' THEN 'AVAILABLE' ELSE status END,
                   updated_at = CURRENT_TIMESTAMP
             WHERE id = :concertId
               AND available_seats < total_seats
            """, nativeQuery = true)
    int increaseAvailableSeats(@Param("concertId") Long concertId);
}
