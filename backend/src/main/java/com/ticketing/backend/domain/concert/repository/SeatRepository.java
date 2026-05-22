package com.ticketing.backend.domain.concert.repository;

import com.ticketing.backend.domain.concert.entity.Seat;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface SeatRepository extends JpaRepository<Seat, Long> {
    List<Seat> findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(Long concertId);
    void deleteByConcertId(Long concertId);
}
