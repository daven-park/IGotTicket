package com.ticketing.backend.domain.point.repository;

import com.ticketing.backend.domain.point.entity.PointLedger;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface PointLedgerRepository extends JpaRepository<PointLedger, Long> {

    // Use the same transaction lock as practice submissions.
    @Query(value = "SELECT 1 FROM pg_advisory_xact_lock(:userId)", nativeQuery = true)
    int lockUser(long userId);

    Optional<PointLedger> findByUserIdAndSourceKey(long userId, String sourceKey);

    @Query(value = """
            SELECT COALESCE(SUM(amount), 0) FROM point_ledger
            WHERE user_id = :userId AND source_type = 'CHALLENGE'
              AND created_at >= :start AND created_at < :end
            """, nativeQuery = true)
    int challengeGranted(long userId, Instant start, Instant end);

    @Query(value = """
            SELECT COUNT(*) FROM point_ledger
            WHERE user_id = :userId AND source_type = 'REAL_PERSONAL'
              AND created_at >= :start AND created_at < :end
            """, nativeQuery = true)
    long personalPaidRounds(long userId, Instant start, Instant end);

    @Modifying
    @Query(value = """
            INSERT INTO point_ledger (user_id, amount, source_type, source_key, created_at)
            SELECT id, :amount, :sourceType, :sourceKey, :at
            FROM users WHERE id = :userId AND role <> 'BOT'
            ON CONFLICT (source_key) DO NOTHING
            """, nativeQuery = true)
    int insertGrant(long userId, int amount, String sourceType, String sourceKey, Instant at);

    @Modifying
    @Query(value = """
            INSERT INTO point_ledger (user_id, amount, source_type, source_key, created_at)
            SELECT entry.user_id, 10, 'REAL_PUBLIC_JOIN', concat(:keyPrefix, entry.user_id, ':join'), :at
            FROM real_room_entries entry JOIN users participant ON participant.id = entry.user_id
            WHERE entry.room_id = :roundId AND participant.role <> 'BOT'
            ON CONFLICT (source_key) DO NOTHING
            """, nativeQuery = true)
    void insertRoundJoinGrants(long roundId, String keyPrefix, Instant at);

    List<PointLedger> findByUserIdAndSourceKeyIn(long userId, List<String> keys);

    @Query(value = """
            SELECT COALESCE(SUM(amount), 0) AS "balance",
                   COALESCE(SUM(amount) FILTER (WHERE source_type = 'CHALLENGE'
                       AND created_at >= :start AND created_at < :end), 0) AS "challengeGranted",
                   COALESCE(SUM(amount) FILTER (WHERE source_type IN (
                       'CHALLENGE', 'REAL_PERSONAL', 'REAL_PUBLIC_SUCCESS', 'REAL_PUBLIC_JOIN', 'BET_WIN')
                       AND created_at >= :start AND created_at < :end), 0) AS "gameGranted",
                   COUNT(*) FILTER (WHERE source_type = 'REAL_PERSONAL'
                       AND created_at >= :start AND created_at < :end) AS "personalPaidRounds",
                   (SELECT COUNT(*) FROM real_bets
                    WHERE user_id = :userId AND created_at >= :start AND created_at < :end) AS "betsPlaced"
            FROM point_ledger WHERE user_id = :userId
            """, nativeQuery = true)
    Summary summarize(long userId, Instant start, Instant end);

    @Query(value = """
            WITH ranked AS (
                SELECT participant.id AS "userId", participant.name AS nickname, COUNT(*) AS wins,
                       SUM(entry.amount) AS "wonPoints",
                       ROW_NUMBER() OVER (
                           ORDER BY SUM(entry.amount) DESC, MAX(entry.created_at), participant.id
                       ) AS rank
                FROM point_ledger entry JOIN users participant ON participant.id = entry.user_id
                WHERE entry.source_type = 'BET_WIN' AND participant.role <> 'BOT'
                  AND entry.created_at >= :start AND entry.created_at < :end
                GROUP BY participant.id
            )
            SELECT * FROM ranked WHERE rank <= :limit OR "userId" = :userId ORDER BY rank
            """, nativeQuery = true)
    List<MonthlyWin> monthlyBetWins(long userId, Instant start, Instant end, long limit);

    long countByUserId(long userId);

    @Query(value = """
            SELECT * FROM point_ledger WHERE user_id = :userId
            ORDER BY created_at DESC, id DESC LIMIT :size OFFSET :offset
            """, nativeQuery = true)
    List<PointLedger> history(long userId, int size, long offset);

    interface Summary {
        long getBalance();
        long getChallengeGranted();
        long getGameGranted();
        long getPersonalPaidRounds();
        long getBetsPlaced();
    }

    interface MonthlyWin {
        long getUserId();
        String getNickname();
        long getWins();
        long getWonPoints();
        long getRank();
    }
}
