package com.ticketing.backend.domain.aggregator.collector;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Parses "yyyy.MM.dd", "yyyy.MM.dd - yyyy.MM.dd" and "yyyy.MM.dd ~ yyyy.MM.dd" (AGG-03). */
public record PerformancePeriod(LocalDate startDate, LocalDate endDate) {

    private static final Pattern PERIOD =
            Pattern.compile("(\\d{4}\\.\\d{2}\\.\\d{2})(?:\\s*[-~]\\s*(\\d{4}\\.\\d{2}\\.\\d{2}))?");
    private static final DateTimeFormatter DATE =
            DateTimeFormatter.ofPattern("uuuu.MM.dd").withResolverStyle(ResolverStyle.STRICT);

    public static Optional<PerformancePeriod> parse(String text) {
        if (text == null) {
            return Optional.empty();
        }
        Matcher matcher = PERIOD.matcher(text.strip());
        if (!matcher.matches()) {
            return Optional.empty();
        }
        try {
            LocalDate start = LocalDate.parse(matcher.group(1), DATE);
            String endText = matcher.group(2);
            LocalDate end = endText == null ? start : LocalDate.parse(endText, DATE);
            return end.isBefore(start) ? Optional.empty() : Optional.of(new PerformancePeriod(start, end));
        } catch (DateTimeParseException e) {
            return Optional.empty();
        }
    }
}
