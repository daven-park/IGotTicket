package com.ticketing.game;

import com.ticketing.backend.domain.practice.dto.PracticePointsStatus;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.entity.PracticeResult;
import com.ticketing.backend.domain.practice.service.PracticePointsHook;
import com.ticketing.backend.domain.practice.service.PracticeSubmissionConflictException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
class ChallengeGrantOutbox implements PracticePointsHook {
    private final JdbcClient jdbc;

    ChallengeGrantOutbox(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public PracticeResultResponse recordChallenge(Long userId, PracticeResult result, PracticeResultRequest request,
                                                  boolean bestUpdated) {
        UUID submissionId = request.submissionId() == null ? UUID.randomUUID() : UUID.fromString(request.submissionId());
        jdbc.sql("""
                INSERT INTO challenge_grant_outbox (result_id, user_id, submission_id, best_updated)
                VALUES (:resultId, :userId, :submissionId, :bestUpdated)
                """).param("resultId", result.getId()).param("userId", userId)
                .param("submissionId", submissionId).param("bestUpdated", bestUpdated).update();
        return submission(result.getId(), bestUpdated, null);
    }

    @Override
    public Optional<PracticeResultResponse> existingChallenge(Long userId, PracticeResultRequest request) {
        return jdbc.sql("""
                SELECT o.result_id, o.best_updated, o.amount, r.site_id, r.reached_round, r.total_ms
                FROM challenge_grant_outbox o JOIN practice_result r ON r.id = o.result_id
                WHERE o.user_id = :userId AND o.submission_id = :submissionId
                """).param("userId", userId).param("submissionId", UUID.fromString(request.submissionId()))
                .query((row, number) -> {
                    if (!request.siteId().equals(row.getString("site_id"))
                            || request.reachedRound() != row.getInt("reached_round")
                            || request.totalMs() != row.getLong("total_ms")) {
                        throw new PracticeSubmissionConflictException();
                    }
                    return submission(row.getLong("result_id"), row.getBoolean("best_updated"),
                            row.getObject("amount", Integer.class));
                }).optional();
    }

    @Override
    public Optional<PracticePointsStatus> challengePoints(Long userId, long resultId) {
        return jdbc.sql("""
                SELECT amount FROM challenge_grant_outbox WHERE user_id = :userId AND result_id = :resultId
                """).param("userId", userId).param("resultId", resultId)
                .query((row, number) -> PracticePointsStatus.fromAmount(row.getObject("amount", Integer.class)))
                .optional();
    }

    Optional<Grant> claim() {
        UUID token = UUID.randomUUID();
        return jdbc.sql("""
                WITH due AS (
                    SELECT result_id FROM challenge_grant_outbox
                    WHERE completed_at IS NULL AND blocked_at IS NULL AND next_attempt_at <= now()
                      AND (lease_until IS NULL OR lease_until <= now())
                    ORDER BY next_attempt_at, result_id
                    LIMIT 1 FOR UPDATE SKIP LOCKED
                )
                UPDATE challenge_grant_outbox o
                SET lease_token = :token, lease_until = now() + interval '30 seconds',
                    attempt_count = LEAST(o.attempt_count, 31) + 1
                FROM due, practice_result r
                WHERE due.result_id = o.result_id AND r.id = o.result_id
                RETURNING o.result_id, o.user_id, o.submission_id, o.attempt_count, r.reached_round
                """).param("token", token)
                .query((row, number) -> new Grant(row.getLong("result_id"), row.getLong("user_id"),
                        row.getObject("submission_id", UUID.class), row.getInt("reached_round"),
                        row.getInt("attempt_count"), token)).optional();
    }

    void complete(Grant grant, int amount) {
        leased("""
                UPDATE challenge_grant_outbox
                SET amount = :amount, completed_at = now(), lease_token = NULL, lease_until = NULL
                """, grant).param("amount", amount).update();
    }

    void reschedule(Grant grant) {
        int delaySeconds = 1 << Math.min(grant.attempt() - 1, 6);
        leased("""
                UPDATE challenge_grant_outbox
                SET next_attempt_at = now() + make_interval(secs => :delay),
                    lease_token = NULL, lease_until = NULL
                """, grant).param("delay", delaySeconds).update();
    }

    boolean block(Grant grant) {
        return leased("""
                UPDATE challenge_grant_outbox
                SET blocked_at = now(), lease_token = NULL, lease_until = NULL
                """, grant).update() == 1;
    }

    private JdbcClient.StatementSpec leased(String update, Grant grant) {
        return jdbc.sql(update + " WHERE result_id = :resultId AND lease_token = :token AND lease_until > now()")
                .param("resultId", grant.resultId()).param("token", grant.token());
    }

    private static PracticeResultResponse submission(long resultId, boolean bestUpdated, Integer amount) {
        var points = PracticePointsStatus.fromAmount(amount);
        return new PracticeResultResponse(resultId, bestUpdated, points.pointsGranted(), points.pointsStatus());
    }

    record Grant(long resultId, long userId, UUID submissionId, int reachedRound, int attempt, UUID token) {}
}
