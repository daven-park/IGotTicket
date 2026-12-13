package com.ticketing.backend.domain.point.controller;

import com.ticketing.backend.domain.point.dto.MonthlyBetRanking;
import com.ticketing.backend.domain.point.dto.PointGrant;
import com.ticketing.backend.domain.point.dto.PointsSummary;
import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.response.PageResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/points")
@RequiredArgsConstructor
public class PointsController {

    private final PointsService points;

    @GetMapping("/me")
    public ApiResponse<PointsSummary> me(@AuthenticationPrincipal AuthenticatedUser user) {
        return ApiResponse.success(points.summary(user.getId()));
    }

    @GetMapping("/bets/monthly")
    public ApiResponse<MonthlyBetRanking> monthlyBetRanking(
            @AuthenticationPrincipal AuthenticatedUser user,
            @RequestParam(required = false) String limit) {
        int size = limit == null ? 5 : Integer.parseInt(limit);
        if (size < 1 || size > 50) {
            throw new IllegalArgumentException("월간 배수 도전 랭킹의 크기는 1~50이어야 합니다.");
        }
        return ApiResponse.success(points.monthlyBetRanking(user.getId(), size));
    }

    @GetMapping("/history")
    public ApiResponse<PageResponse<PointGrant>> history(
            @AuthenticationPrincipal AuthenticatedUser user,
            @RequestParam(required = false) String page,
            @RequestParam(required = false) String size) {
        return ApiResponse.success(points.history(user.getId(), page == null ? 0 : Integer.parseInt(page),
                size == null ? 20 : Integer.parseInt(size)));
    }
}
