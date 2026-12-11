package com.ticketing.backend.domain.aggregator.controller;

import com.ticketing.backend.domain.aggregator.dto.ExternalConcertResponse;
import com.ticketing.backend.domain.aggregator.service.ExternalConcertQueryService;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.response.PageResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/external-concerts")
@RequiredArgsConstructor
public class ExternalConcertController {

    private final ExternalConcertQueryService queryService;

    @GetMapping
    public ResponseEntity<ApiResponse<PageResponse<ExternalConcertResponse>>> getConcerts(
            @RequestParam(required = false) String source,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String startFrom,
            @RequestParam(required = false) String startTo
    ) {
        return ResponseEntity.ok(ApiResponse.success(queryService.getConcerts(source, page, size, startFrom, startTo)));
    }
}
