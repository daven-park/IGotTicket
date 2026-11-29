package com.ticketing.backend.domain.booking.repository;

import com.ticketing.backend.domain.booking.entity.Booking;
import jakarta.persistence.LockModeType;
import jakarta.persistence.QueryHint;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.QueryHints;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;

public interface BookingRepository extends JpaRepository<Booking, Long> {

    @EntityGraph(attributePaths = {"concert", "seat", "seat.concert", "user"})
    List<Booking> findByUserIdOrderByBookedAtDesc(Long userId);

    @EntityGraph(attributePaths = {"concert", "seat", "seat.concert", "user"})
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    Optional<Booking> findWithDetailsById(Long id);

    boolean existsByConcertId(Long concertId);

    @Transactional(readOnly = true, timeout = 3)
    @QueryHints(@QueryHint(name = "jakarta.persistence.query.timeout", value = "3000"))
    @Query(value = """
            SELECT COUNT(*)
            FROM seats s
            LEFT JOIN bookings b ON b.seat_id = s.id AND b.status = 'CONFIRMED'
            WHERE (s.status = 'SOLD') <> (b.id IS NOT NULL)
            """, nativeQuery = true)
    long countInconsistentSeats();
}
