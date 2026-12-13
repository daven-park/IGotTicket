package com.ticketing.backend.domain.point.controller;

import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Positive;
import lombok.RequiredArgsConstructor;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
@ConditionalOnProperty(name = "practice.bridge.enabled", havingValue = "true")
public class InternalPointsController {
    public static final String CHALLENGE_PATH = "/internal/points/challenge";

    private final PointsService points;

    @PostMapping(CHALLENGE_PATH)
    public ChallengeGrantResponse grantChallenge(@RequestBody @Valid ChallengeGrantRequest request) {
        int pointsGranted = points.grantGameChallenge(
                request.userId(), request.resultId(), request.reachedRound(), request.submissionId());
        return new ChallengeGrantResponse(pointsGranted);
    }

    public record ChallengeGrantRequest(
            @NotNull @Positive Long userId,
            @NotNull @Positive Long resultId,
            @NotNull @Positive @Max(PracticeResultRequest.MAX_REACHED_ROUND) Integer reachedRound,
            @Pattern(regexp = PracticeResultRequest.SUBMISSION_ID_PATTERN) String submissionId
    ) {}

    public record ChallengeGrantResponse(int pointsGranted) {}
}
