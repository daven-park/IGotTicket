package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface RealRoomRepository extends JpaRepository<RealRoom, Long>, RealConcertAccess {

    Optional<RealRoom> findByIdAndUserId(Long id, Long userId);

    Optional<RealRoom> findByConcertId(Long concertId);

    Optional<RealRoom> findByConcertIdAndUserId(Long concertId, Long userId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT room FROM RealRoom room WHERE room.concertId = :concertId AND room.userId = :userId")
    Optional<RealRoom> findOwnedRoomForUpdate(@Param("concertId") Long concertId, @Param("userId") Long userId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT room FROM RealRoom room WHERE room.id = :id")
    Optional<RealRoom> lockRoom(@Param("id") Long id);

    @Query(value = """
            SELECT EXISTS (SELECT 1 FROM concerts WHERE id = :concertId AND kind = 'REAL')
               AND EXISTS (SELECT 1 FROM users WHERE id = :userId AND role <> 'BOT')
            """, nativeQuery = true)
    boolean hasRealConcertAndHumanPlayer(Long concertId, long userId);

    @Query(value = "SELECT EXISTS (SELECT 1 FROM users WHERE id = :userId AND role <> 'BOT')", nativeQuery = true)
    boolean isHumanPlayer(long userId);

    // Settle bets in the next statement so it sees placements committed while this update waited for room locks.
    @Query(value = """
            WITH closed AS (
                UPDATE real_rooms SET status = 'CLOSED', closed_at = :now
                WHERE concert_id = :concertId AND user_id = :userId AND status <> 'CLOSED'
                  AND EXISTS (SELECT 1 FROM concerts WHERE id = :concertId AND kind = 'REAL' AND available_seats = 0)
                RETURNING id
            )
            SELECT id FROM closed
            """, nativeQuery = true)
    List<Long> closeIfSoldOut(@Param("concertId") Long concertId, @Param("userId") Long userId,
                              @Param("now") Instant now);

    Optional<RealRoom> findByUserIdAndStatusNotAndExpiresAtAfter(Long userId, RealRoomStatus status, Instant now);

    boolean existsByUserIdAndStatusNot(Long userId, RealRoomStatus status);

    @Query(value = """
            WITH closed AS (
                UPDATE real_rooms SET status = 'CLOSED', closed_at = expires_at
                WHERE user_id = :userId AND status <> 'CLOSED' AND expires_at <= :now
                RETURNING id
            )
            SELECT id FROM closed
            """, nativeQuery = true)
    List<Long> closeExpiredForUser(@Param("userId") Long userId, @Param("now") Instant now);

    @Query(value = """
            WITH closed AS (
                UPDATE real_rooms SET status = 'CLOSED', closed_at = expires_at
                WHERE mode = 'PERSONAL' AND status <> 'CLOSED' AND expires_at <= :now
                RETURNING id
            )
            SELECT id FROM closed
            """, nativeQuery = true)
    List<Long> closeExpired(@Param("now") Instant now);

    @Modifying
    @Query(value = """
            UPDATE real_rooms SET status = 'OPEN'
            WHERE mode = 'PERSONAL' AND status = 'WAITING' AND open_at <= :now AND expires_at > :now
            """, nativeQuery = true)
    int openReady(@Param("now") Instant now);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT room FROM RealRoom room WHERE room.id = :id AND room.mode = PUBLIC")
    Optional<RealRoom> lockPublicRound(@Param("id") Long id);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
            SELECT room FROM RealRoom room
            WHERE room.mode = PUBLIC AND room.concertId = :concertId AND EXISTS (
                SELECT 1 FROM RealRoomEntry entry WHERE entry.id.roomId = room.id AND entry.id.userId = :userId
            )
            """)
    Optional<RealRoom> lockJoinedPublicRound(@Param("concertId") Long concertId, @Param("userId") Long userId);

    @Query(value = "SELECT available_seats = 0 FROM concerts WHERE id = :concertId", nativeQuery = true)
    boolean isSoldOut(@Param("concertId") Long concertId);

    @Query("""
            SELECT room.id FROM RealRoom room
            WHERE room.mode = PUBLIC AND room.status = WAITING
              AND room.openAt <= :now AND room.expiresAt > :now
            ORDER BY room.id
            """)
    List<Long> publicRoundsReadyToOpen(@Param("now") Instant now);

    @Query(value = """
            SELECT count(*) FROM real_rooms
            WHERE mode = 'PUBLIC' AND slot_start < :slot AND expires_at > :slot
              AND (status <> 'CLOSED' OR closed_at > :slot)
            """, nativeQuery = true)
    long countPublicRoundsAtSlot(@Param("slot") Instant slot);

    @Query("SELECT count(room) FROM RealRoom room WHERE room.mode = PUBLIC AND room.status <> CLOSED")
    long countUnclosedPublicRounds();

    @Query("SELECT count(room) FROM RealRoom room WHERE room.mode = PUBLIC")
    long countPublicRounds();

    boolean existsBySlotStart(Instant slotStart);

    @Query("""
            SELECT room FROM RealRoom room
            WHERE room.mode = PUBLIC AND room.status = :status AND room.expiresAt > :now
            ORDER BY room.openAt, room.id LIMIT 1
            """)
    Optional<RealRoom> findNextPublicRound(@Param("status") RealRoomStatus status, @Param("now") Instant now);

    @Query("""
            SELECT room FROM RealRoom room WHERE room.mode = PUBLIC AND room.status = CLOSED
            ORDER BY room.slotStart DESC LIMIT 1
            """)
    Optional<RealRoom> findLastClosedPublicRound();
}
