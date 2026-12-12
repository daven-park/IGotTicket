package com.ticketing.backend.domain.real.controller;

import com.ticketing.backend.domain.real.dto.RealBetResponse;
import com.ticketing.backend.domain.real.entity.RealBet;
import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.domain.real.service.RealBetService;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/real/rooms/{roomId}/bet")
@RequiredArgsConstructor
public class RealBetController {

    private final RealBetService bets;

    @PostMapping
    public ResponseEntity<ApiResponse<RealBetResponse>> place(@AuthenticationPrincipal AuthenticatedUser user,
                                                               @PathVariable long roomId,
                                                               @RequestBody JsonNode body) {
        var target = body.get("target");
        var stake = body.get("stake");
        if (target == null || !target.isString() || stake == null || !stake.isIntegralNumber()
                || !stake.canConvertToInt()) {
            throw invalidRequest();
        }

        RealBet.Target goal;
        try {
            goal = RealBet.Target.valueOf(target.stringValue());
        } catch (IllegalArgumentException exception) {
            throw invalidRequest();
        }
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success(bets.place(roomId, user.getId(), goal, stake.intValue())));
    }

    @GetMapping
    public ResponseEntity<ApiResponse<RealBetResponse>> myBet(@AuthenticationPrincipal AuthenticatedUser user,
                                                               @PathVariable long roomId) {
        return bets.myBet(roomId, user.getId()).map(bet -> ResponseEntity.ok(ApiResponse.success(bet)))
                .orElseGet(() -> ResponseEntity.noContent().build());
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiResponse<Void>> handleUnreadableRequest() {
        var invalid = invalidRequest();
        return ResponseEntity.badRequest().body(ApiResponse.failure(invalid.getMessage(), invalid.getCode()));
    }

    private RealModeException invalidRequest() {
        return new RealModeException(HttpStatus.BAD_REQUEST, "REAL_BET_INVALID", "목표와 정수 도전 금액을 입력해주세요.");
    }
}
