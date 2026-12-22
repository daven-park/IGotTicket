package com.ticketing.backend.domain.point.service;

import com.ticketing.backend.domain.point.repository.PointLedgerRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.OptionalInt;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class ChallengeGrantSettlement {
    private final JdbcClient jdbc;
    private final PointLedgerRepository ledger;
    private final PointsService points;

    @Transactional
    public OptionalInt settle(long userId, long resultId, int reachedRound, UUID submissionId) {
        ledger.lockUser(userId);
        var receipt = jdbc.sql("""
                SELECT result_id, reached_round, amount FROM challenge_grant_receipt
                WHERE user_id = :userId AND submission_id = :submissionId
                """).param("userId", userId).param("submissionId", submissionId)
                .query((row, number) -> new Receipt(row.getLong("result_id"),
                        row.getInt("reached_round"), row.getInt("amount"))).optional();
        if (receipt.isPresent()) {
            return receipt.get().matches(resultId, reachedRound)
                    ? OptionalInt.of(receipt.get().amount()) : OptionalInt.empty();
        }

        int amount = points.grantGameChallenge(userId, resultId, reachedRound, submissionId.toString());
        jdbc.sql("""
                INSERT INTO challenge_grant_receipt (user_id, submission_id, result_id, reached_round, amount)
                VALUES (:userId, :submissionId, :resultId, :reachedRound, :amount)
                """).param("userId", userId).param("submissionId", submissionId).param("resultId", resultId)
                .param("reachedRound", reachedRound).param("amount", amount).update();
        return OptionalInt.of(amount);
    }

    private record Receipt(long resultId, int reachedRound, int amount) {
        boolean matches(long requestedResult, int requestedRound) {
            return resultId == requestedResult && reachedRound == requestedRound;
        }
    }
}
