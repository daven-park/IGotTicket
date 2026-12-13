package com.ticketing.backend.domain.pet.repository;

import com.ticketing.backend.domain.pet.entity.Pet;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.time.Instant;

public interface PetRepository extends JpaRepository<Pet, Long> {

    @Query(value = """
            SELECT COALESCE(SUM(amount), 0) AS "balance",
                   COALESCE(SUM(amount) FILTER (WHERE source_type = 'PET_IDLE'
                       AND created_at >= :start AND created_at < :end), 0) AS "idlePoints"
            FROM point_ledger WHERE user_id = :userId
            """, nativeQuery = true)
    LedgerTotals ledgerTotals(long userId, Instant start, Instant end);

    interface LedgerTotals {
        long getBalance();
        long getIdlePoints();
    }
}
