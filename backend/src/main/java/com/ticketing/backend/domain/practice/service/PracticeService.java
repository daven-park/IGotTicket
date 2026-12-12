package com.ticketing.backend.domain.practice.service;

import com.ticketing.backend.domain.point.service.PointsService;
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

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class PracticeService {
    private static final int MAX_SUBMISSIONS_PER_WINDOW = 10;
    private final PracticeResultRepository results;
    private final PracticeBestRepository bests;
    private final PointsService points;

    @Transactional
    public PracticeResultResponse submit(Long userId, PracticeResultRequest request) {
        bests.lockUser(userId);
        LocalDateTime cutoff = LocalDateTime.now().minusSeconds(PracticeSubmissionLimitException.RETRY_AFTER_SECONDS);
        if (results.countByUserIdAndCreatedAtGreaterThanEqual(userId, cutoff) >= MAX_SUBMISSIONS_PER_WINDOW) {
            throw new PracticeSubmissionLimitException();
        }
        PracticeResult result = results.save(PracticeResult.builder().userId(userId).mode(request.mode())
                .siteId(request.siteId()).venueId(request.venueId()).reachedRound(request.reachedRound())
                .totalMs(request.totalMs()).build());
        boolean bestUpdated = updateBest(userId, request);
        int pointsGranted = "challenge".equals(request.mode())
                ? points.grantChallenge(userId, result.getId(), request.reachedRound()) : 0;
        return new PracticeResultResponse(result.getId(), bestUpdated, pointsGranted);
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
