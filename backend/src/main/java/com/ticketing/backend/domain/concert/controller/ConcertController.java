package com.ticketing.backend.domain.concert.controller;

import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import com.ticketing.backend.domain.concert.dto.SeatResponse;
import com.ticketing.backend.domain.concert.service.ConcertService;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.response.PageResponse;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/concerts")
@RequiredArgsConstructor
public class ConcertController {

    private final ConcertService concertService;

    @GetMapping
    public ResponseEntity<ApiResponse<PageResponse<ConcertResponse>>> getConcerts(
            @RequestParam(required = false) String search,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size
    ) {
        return ResponseEntity.ok(ApiResponse.success(concertService.getConcerts(search, page, size)));
    }

    @GetMapping("/{concertId}")
    public ResponseEntity<ApiResponse<ConcertResponse>> getConcert(@PathVariable Long concertId) {
        return ResponseEntity.ok(ApiResponse.success(concertService.getConcert(concertId)));
    }

    @GetMapping("/{concertId}/seats")
    public ResponseEntity<ApiResponse<List<SeatResponse>>> getSeats(@PathVariable Long concertId) {
        return ResponseEntity.ok(ApiResponse.success(concertService.getSeats(concertId)));
    }

    @PostMapping
    public ResponseEntity<ApiResponse<ConcertResponse>> createConcert(@RequestBody @Valid ConcertCreateRequest request) {
        ConcertResponse response = concertService.createConcert(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(response));
    }

    @PutMapping("/{concertId}")
    public ResponseEntity<ApiResponse<ConcertResponse>> updateConcert(
            @PathVariable Long concertId,
            @RequestBody @Valid ConcertUpdateRequest request
    ) {
        return ResponseEntity.ok(ApiResponse.success(concertService.updateConcert(concertId, request)));
    }

    @DeleteMapping("/{concertId}")
    public ResponseEntity<ApiResponse<Void>> deleteConcert(@PathVariable Long concertId) {
        concertService.deleteConcert(concertId);
        return ResponseEntity.ok(ApiResponse.successMessage("콘서트가 삭제되었습니다."));
    }
}

