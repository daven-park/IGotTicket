package com.ticketing.backend.domain.practice.service;

import com.ticketing.backend.domain.practice.dto.PracticePointsStatus;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.entity.PracticeResult;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.repository.PracticeResultRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.LocalDateTime;
import java.util.Optional;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class PracticeService {
    private static final int MAX_SUBMISSIONS_PER_WINDOW = 10;
    private final PracticeResultRepository results;
    private final PracticeBestRepository bests;
    private final PracticePointsHook points;

    @Transactional
    public PracticeResultResponse submit(Long userId, PracticeResultRequest request) {
        bests.lockUser(userId);
        boolean challenge = "challenge".equals(request.mode());
        if (challenge && request.submissionId() != null) {
            var existing = points.existingChallenge(userId, request);
            if (existing.isPresent()) return existing.get();
        }
        LocalDateTime cutoff = LocalDateTime.now().minusSeconds(PracticeSubmissionLimitException.RETRY_AFTER_SECONDS);
        if (results.countByUserIdAndCreatedAtGreaterThanEqual(userId, cutoff) >= MAX_SUBMISSIONS_PER_WINDOW) {
            throw new PracticeSubmissionLimitException();
        }
        PracticeResult result = results.save(PracticeResult.builder().userId(userId).mode(request.mode())
                .siteId(request.siteId()).venueId(request.venueId()).reachedRound(request.reachedRound())
                .totalMs(request.totalMs()).build());
        boolean bestUpdated = updateBest(userId, request);
        return challenge ? points.recordChallenge(userId, result, request, bestUpdated)
                : new PracticeResultResponse(result.getId(), bestUpdated, 0);
    }

    public Optional<PracticePointsStatus> challengePoints(Long userId, long resultId) {
        return points.challengePoints(userId, resultId);
    }

    private boolean updateBest(Long userId, PracticeResultRequest request) {
        var current = bests.findByUserIdAndModeAndSiteIdAndVenueId(userId, request.mode(), request.siteId(), request.venueId());
        if (current.isPresent()) {
            return current.get().improveIfBetter(request.reachedRound(), request.totalMs());
        }
        bests.save(PracticeBest.builder().userId(userId).mode(request.mode()).siteId(request.siteId())
                .venueId(request.venueId()).reachedRound(request.reachedRound()).totalMs(request.totalMs()).build());
        return true;
    }
}
