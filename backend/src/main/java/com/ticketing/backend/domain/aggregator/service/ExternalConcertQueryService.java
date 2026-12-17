package com.ticketing.backend.domain.aggregator.service;

import com.ticketing.backend.domain.aggregator.dto.ExternalConcertPageResponse;
import com.ticketing.backend.domain.aggregator.dto.ExternalConcertResponse;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import com.ticketing.backend.domain.aggregator.repository.ExternalConcertRepository;
import com.ticketing.backend.global.response.PageResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;

/** Public read of collected listings (AGG-13). Invalid input raises IllegalArgumentException (400). */
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class ExternalConcertQueryService {

    private static final int MAX_PAGE_SIZE = 50;
    private static final Sort ORDER = Sort.by(Sort.Order.asc("startDate"), Sort.Order.asc("id"));

    private final ExternalConcertRepository repository;

    public ExternalConcertPageResponse getConcerts(String source, int page, int size) {
        return getConcerts(source, page, size, null, null);
    }

    public ExternalConcertPageResponse getConcerts(
            String source, int page, int size, String startFrom, String startTo
    ) {
        Pageable pageable = pageRequest(page, size);
        Optional<ConcertSource> sourceFilter = parseSource(source);
        LocalDate from = parseStartDate(startFrom, "startFrom");
        LocalDate to = parseStartDate(startTo, "startTo");
        if (from != null && to != null && from.isAfter(to)) {
            throw new IllegalArgumentException("startFrom은 startTo 이하여야 합니다.");
        }

        Page<ExternalConcert> concerts;
        if (from != null || to != null || pageable.getOffset() > Integer.MAX_VALUE) {
            String sourceName = sourceFilter.map(Enum::name).orElse(null);
            var rows = repository.findWindow(sourceName, from, to, pageable.getOffset(), size);
            long total = repository.countWindow(sourceName, from, to);
            concerts = new PageImpl<>(rows, pageable, total);
        } else {
            concerts = sourceFilter.isPresent()
                    ? repository.findBySource(sourceFilter.get(), pageable)
                    : repository.findAll(pageable);
        }

        return ExternalConcertPageResponse.from(
                PageResponse.from(concerts.map(ExternalConcertResponse::from)), lastSeenBySource());
    }

    private Map<ConcertSource, LocalDateTime> lastSeenBySource() {
        Map<ConcertSource, LocalDateTime> timestamps = new EnumMap<>(ConcertSource.class);
        for (ConcertSource source : ConcertSource.values()) {
            if (source != ConcertSource.INTERNAL) {
                timestamps.put(source, null);
            }
        }
        for (var row : repository.findLastSeenBySource()) {
            timestamps.put(row.getSource(), row.getLastSeenAt());
        }
        return timestamps;
    }

    private static LocalDate parseStartDate(String value, String parameter) {
        if (value == null) {
            return null;
        }
        String errorMessage = "요청 파라미터 형식이 올바르지 않습니다: " + parameter;
        if (!value.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")) {
            throw new IllegalArgumentException(errorMessage);
        }
        try {
            return LocalDate.parse(value);
        } catch (DateTimeParseException e) {
            throw new IllegalArgumentException(errorMessage, e);
        }
    }

    private static Pageable pageRequest(int page, int size) {
        if (page < 0) {
            throw new IllegalArgumentException("page는 0 이상이어야 합니다.");
        }
        if (size < 1 || size > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("size는 1 이상 " + MAX_PAGE_SIZE + " 이하여야 합니다.");
        }
        return PageRequest.of(page, size, ORDER);
    }

    private static Optional<ConcertSource> parseSource(String source) {
        if (source == null || source.isBlank()) {
            return Optional.empty();
        }
        String name = source.strip().toUpperCase(Locale.ROOT);
        ConcertSource parsed = Arrays.stream(ConcertSource.values())
                .filter(candidate -> candidate.name().equals(name))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException("지원하지 않는 출처입니다."));
        if (parsed == ConcertSource.INTERNAL) {
            throw new IllegalArgumentException("자체 공연은 /api/concerts에서 조회합니다.");
        }
        return Optional.of(parsed);
    }
}
