package com.ticketing.backend.domain.booking.repository;

import com.ticketing.backend.domain.booking.entity.Booking;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface BookingRepository extends JpaRepository<Booking, Long> {

    @EntityGraph(attributePaths = {"concert", "seat", "seat.concert", "user"})
    List<Booking> findByUserIdOrderByBookedAtDesc(Long userId);

    @EntityGraph(attributePaths = {"concert", "seat", "seat.concert", "user"})
    Optional<Booking> findWithDetailsById(Long id);

    boolean existsByConcertId(Long concertId);
}
