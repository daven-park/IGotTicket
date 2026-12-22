package com.ticketing.backend.domain.practice.controller;

import com.ticketing.backend.domain.practice.dto.PracticePointsStatus;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.dto.PracticeRecordResponse;
import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.dto.PracticeRankingResponse;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.domain.practice.service.PracticeSubmissionConflictException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.domain.practice.service.PracticeCaller;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.lang.Nullable;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import java.util.Map;

@RestController
@RequestMapping("/api/practice")
@RequiredArgsConstructor
public class PracticeController {
    private final PracticeService service;
    private final PracticeQueryService queries;

    @GetMapping("/records/me")
    public ResponseEntity<ApiResponse<Map<String, PracticeRecordResponse>>> myRecords(@AuthenticationPrincipal PracticeCaller principal) {
        if (principal == null || principal.getId() == null) throw new UnauthorizedException("인증이 필요합니다.");
        return ResponseEntity.ok(ApiResponse.success(queries.getMyRecords(principal.getId())));
    }

    @GetMapping("/ranking")
    public ResponseEntity<ApiResponse<PracticeRankingResponse>> ranking(
            @AuthenticationPrincipal @Nullable PracticeCaller principal,
            @RequestParam String mode, @RequestParam String siteId, @RequestParam(required = false) String venueId,
            @RequestParam(defaultValue = "ALL") String period, @RequestParam(defaultValue = "10") int limit) {
        var query = new PracticeRankingQuery(mode, siteId, venueId, period, limit);
        Long userId = principal == null ? null : principal.getId();
        var ranking = userId == null ? queries.getRanking(query) : queries.getRanking(query, userId);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).varyBy(HttpHeaders.AUTHORIZATION)
                .body(ApiResponse.success(ranking));
    }

    @PostMapping("/results")
    public ResponseEntity<ApiResponse<PracticeResultResponse>> submit(
            @AuthenticationPrincipal PracticeCaller principal, @RequestBody @Valid PracticeResultRequest request) {
        if (principal == null || principal.getId() == null) throw new UnauthorizedException("인증이 필요합니다.");
        return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(service.submit(principal.getId(), request)));
    }

    @GetMapping("/results")
    public ResponseEntity<ApiResponse<PracticePointsStatus>> challengePoints(
            @AuthenticationPrincipal PracticeCaller principal, @RequestParam long resultId) {
        if (principal == null || principal.getId() == null) throw new UnauthorizedException("인증이 필요합니다.");
        var points = service.challengePoints(principal.getId(), resultId);
        if (points.isEmpty()) return ResponseEntity.status(HttpStatus.NOT_FOUND).cacheControl(CacheControl.noStore())
                .body(ApiResponse.failure("지급 상태를 찾을 수 없습니다."));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(ApiResponse.success(points.get()));
    }

    @ExceptionHandler(PracticeSubmissionConflictException.class)
    public ResponseEntity<ApiResponse<Void>> conflictingSubmission(PracticeSubmissionConflictException error) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.failure(error.getMessage()));
    }

}
