package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.entity.RealRoomEntry;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface RealRoomEntryRepository extends JpaRepository<RealRoomEntry, RealRoomEntryId> {

    @Modifying
    @Query(value = """
            INSERT INTO real_room_entries (room_id, user_id, click_ms, queue_position, queue_total)
            VALUES (:roomId, :userId, :clickMs, :queuePosition, :queueTotal)
            ON CONFLICT (room_id, user_id) DO NOTHING
            """, nativeQuery = true)
    void insertFirstEntry(@Param("roomId") Long roomId, @Param("userId") Long userId,
                          @Param("clickMs") long clickMs, @Param("queuePosition") int queuePosition,
                          @Param("queueTotal") int queueTotal);
}
