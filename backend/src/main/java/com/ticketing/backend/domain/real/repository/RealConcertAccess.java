package com.ticketing.backend.domain.real.repository;

public interface RealConcertAccess {

    boolean existsByConcertIdAndUserId(Long concertId, Long userId);
}
