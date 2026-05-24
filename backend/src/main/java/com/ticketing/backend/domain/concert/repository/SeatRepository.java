package com.ticketing.backend.domain.concert.repository;

import com.ticketing.backend.domain.concert.entity.Seat;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface SeatRepository extends JpaRepository<Seat, Long> {
    List<Seat> findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(Long concertId);
}
