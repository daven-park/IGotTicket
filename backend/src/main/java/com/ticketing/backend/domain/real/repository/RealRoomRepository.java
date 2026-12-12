package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;
import java.util.Optional;

public interface RealRoomRepository extends JpaRepository<RealRoom, Long> {

    Optional<RealRoom> findByIdAndUserId(Long id, Long userId);

    Optional<RealRoom> findByConcertId(Long concertId);

    boolean existsByConcertIdAndUserId(Long concertId, Long userId);

    Optional<RealRoom> findByUserIdAndStatusNotAndExpiresAtAfter(Long userId, RealRoomStatus status, Instant now);

    boolean existsByUserIdAndStatusNot(Long userId, RealRoomStatus status);

    @Modifying
    @Query(value = """
            UPDATE real_rooms SET status = 'CLOSED'
            WHERE user_id = :userId AND status <> 'CLOSED' AND expires_at <= :now
            """, nativeQuery = true)
    int closeExpiredForUser(@Param("userId") Long userId, @Param("now") Instant now);

    @Modifying
    @Query(value = """
            UPDATE real_rooms SET status = 'CLOSED'
            WHERE status <> 'CLOSED' AND expires_at <= :now
            """, nativeQuery = true)
    int closeExpired(@Param("now") Instant now);

    @Modifying
    @Query(value = """
            UPDATE real_rooms SET status = 'OPEN'
            WHERE status = 'WAITING' AND open_at <= :now AND expires_at > :now
            """, nativeQuery = true)
    int openReady(@Param("now") Instant now);
}
