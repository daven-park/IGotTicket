package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.entity.RealBet;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface RealBetRepository extends JpaRepository<RealBet, Long> {

    Optional<RealBet> findByUserIdAndRoomId(long userId, long roomId);

    boolean existsByUserIdAndRoomId(long userId, long roomId);

    Optional<RealBet> findByUserIdAndRoomIdAndStatus(long userId, long roomId, RealBet.Status status);

    @Modifying
    @Query("""
            UPDATE RealBet bet SET bet.status = LOST, bet.settledAt = :at
            WHERE bet.roomId IN :roomIds AND bet.status = PLACED
            """)
    void settleOpenBetsAsLost(List<Long> roomIds, Instant at);
}
