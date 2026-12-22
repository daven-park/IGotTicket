package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.entity.RealRoomEntry;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;
import java.util.List;

public interface RealRoomEntryRepository extends JpaRepository<RealRoomEntry, RealRoomEntryId> {

    @Modifying
    @Query(value = """
            INSERT INTO real_room_entries (room_id, user_id, click_ms, queue_position, queue_total, estimated_queue_wait_seconds)
            VALUES (:roomId, :userId, :clickMs, :queuePosition, :queueTotal, :estimate)
            ON CONFLICT (room_id, user_id) DO NOTHING
            """, nativeQuery = true)
    void insertFirstEntry(@Param("roomId") Long roomId, @Param("userId") Long userId,
                          @Param("clickMs") long clickMs, @Param("queuePosition") int queuePosition,
                          @Param("queueTotal") int queueTotal, @Param("estimate") Long estimate);

    @Modifying
    @Query(value = """
            INSERT INTO real_room_entries (room_id, user_id) VALUES (:roomId, :userId)
            ON CONFLICT (room_id, user_id) DO NOTHING
            """, nativeQuery = true)
    void join(@Param("roomId") Long roomId, @Param("userId") Long userId);

    @Modifying
    @Query(value = """
            UPDATE real_room_entries SET click_ms = :clickMs, queue_position = :position, queue_total = :total,
                estimated_queue_wait_seconds = :estimate
            WHERE room_id = :roomId AND user_id = :userId AND click_ms IS NULL
            """, nativeQuery = true)
    void recordFirstPublicEntry(@Param("roomId") Long roomId, @Param("userId") Long userId,
                                @Param("clickMs") long clickMs, @Param("position") int position,
                                @Param("total") int total, @Param("estimate") Long estimate);

    @Modifying
    @Query(value = """
            UPDATE real_room_entries SET sold_out_at = :at
            WHERE room_id = :roomId AND user_id = :userId
                AND click_ms IS NOT NULL AND booked_at IS NULL AND sold_out_at IS NULL
            """, nativeQuery = true)
    void recordSoldOut(@Param("roomId") Long roomId, @Param("userId") Long userId, @Param("at") Instant at);

    @Query(value = """
            SELECT count(*) FROM real_room_entries entry JOIN users participant ON participant.id = entry.user_id
            WHERE entry.room_id = :roomId AND participant.role <> 'BOT'
            """, nativeQuery = true)
    int countParticipants(@Param("roomId") Long roomId);

    @Query(value = """
            SELECT entry.user_id AS "userId", participant.name AS nickname, entry.click_ms AS "clickMs",
                   CAST(trunc(extract(epoch FROM (entry.booked_at - room.open_at)) * 1000) AS bigint) AS "totalMs"
            FROM real_room_entries entry
            JOIN real_rooms room ON room.id = entry.room_id
            JOIN users participant ON participant.id = entry.user_id
            WHERE entry.room_id = :roomId AND entry.booked_at IS NOT NULL AND participant.role <> 'BOT'
            ORDER BY "totalMs", "clickMs", entry.user_id
            """, nativeQuery = true)
    List<SecuredParticipant> findSecuredParticipants(@Param("roomId") Long roomId);

    interface SecuredParticipant {
        long getUserId();
        String getNickname();
        long getClickMs();
        long getTotalMs();
    }
}
