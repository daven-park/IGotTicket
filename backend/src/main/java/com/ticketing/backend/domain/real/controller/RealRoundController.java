package com.ticketing.backend.domain.real.controller;

import com.ticketing.backend.domain.real.dto.RealPublicRound;
import com.ticketing.backend.domain.real.dto.RealRoundRanking;
import com.ticketing.backend.domain.real.service.RealRoundService;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/real/rounds")
@RequiredArgsConstructor
public class RealRoundController {

    private final RealRoundService rounds;

    @GetMapping("/next")
    public ResponseEntity<ApiResponse<RealPublicRound>> next(@AuthenticationPrincipal AuthenticatedUser user) {
        rounds.requireEnabled();
        return rounds.next(user.getId()).map(round -> ResponseEntity.ok(ApiResponse.success(round)))
                .orElseGet(() -> ResponseEntity.noContent().build());
    }

    @PostMapping("/{roundId}/join")
    public ApiResponse<RealPublicRound> join(@AuthenticationPrincipal AuthenticatedUser user,
                                             @PathVariable Long roundId) {
        rounds.requireEnabled();
        return ApiResponse.success(rounds.join(roundId, user.getId()));
    }

    @GetMapping("/{roundId}/ranking")
    public ApiResponse<RealRoundRanking> ranking(@AuthenticationPrincipal AuthenticatedUser user,
                                                @PathVariable Long roundId, @RequestParam(required = false) String limit) {
        rounds.requireEnabled();
        return ApiResponse.success(rounds.ranking(roundId, user.getId(), parseLimit(limit)));
    }

    @GetMapping("/last/ranking")
    public ResponseEntity<ApiResponse<RealRoundRanking>> lastRanking(
            @AuthenticationPrincipal AuthenticatedUser user, @RequestParam(required = false) String limit) {
        rounds.requireEnabled();
        return rounds.lastRanking(user.getId(), parseLimit(limit)).map(ranking -> ResponseEntity.ok(ApiResponse.success(ranking)))
                .orElseGet(() -> ResponseEntity.noContent().build());
    }

    private int parseLimit(String limit) {
        return limit == null ? 5 : Integer.parseInt(limit);
    }
}
