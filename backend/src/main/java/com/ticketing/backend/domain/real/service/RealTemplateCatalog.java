package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.real.dto.RealTemplate;
import com.ticketing.backend.domain.real.dto.RealTemplatesResponse;
import com.ticketing.backend.domain.real.dto.RealTemplatesResponse.SeatOption;
import com.ticketing.backend.domain.real.exception.RealModeException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
class RealTemplateCatalog {

    static final int DEFAULT_WAIT = 5;

    private static final List<RealTemplate.Round> ROUNDS = List.of(
            new RealTemplate.Round(1, "2027-01-15T19:00:00+09:00"),
            new RealTemplate.Round(2, "2027-01-16T18:00:00+09:00"),
            new RealTemplate.Round(3, "2027-01-17T17:00:00+09:00"));
    private static final List<RealTemplate> TEMPLATES = List.of(
            new RealTemplate("last-train", "노을빛 소년단", "노을빛 소년단 2027 투어 〈LAST TRAIN〉",
                    "KSPO DOME", "nol", null, ROUNDS, true, null),
            new RealTemplate("new-year-orchestra", "별빛 오케스트라", "별빛 오케스트라 신년 음악회",
                    "고척스카이돔", "melon", null, ROUNDS, false, 20),
            new RealTemplate("wave-band", "파도타기 밴드", "파도타기 밴드 2027 단독 공연",
                    "올림픽홀", "yes24", null, ROUNDS, false, null));
    private static final List<Integer> SEATS = List.of(300, 500, 1000, 3000, 5000, 10000);
    private static final List<Integer> BOTS = List.of(1000, 3000);
    private static final List<Integer> WAITS = List.of(1, 3, 5);

    private final int maxOpenSeats;

    RealTemplateCatalog(@Value("${real.max-open-seats}") int maxOpenSeats) {
        this.maxOpenSeats = maxOpenSeats;
    }

    RealTemplatesResponse list() {
        return new RealTemplatesResponse(TEMPLATES,
                SEATS.stream().map(seats -> new SeatOption(seats, seats <= maxOpenSeats)).toList(),
                BOTS, WAITS, DEFAULT_WAIT);
    }

    RealTemplate get(String templateId) {
        return TEMPLATES.stream()
                .filter(template -> template.templateId().equals(templateId))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException("알 수 없는 실전 템플릿입니다."));
    }

    void validateOptions(int seats, int bots, int wait) {
        if (!SEATS.contains(seats) || !BOTS.contains(bots) || !WAITS.contains(wait)) {
            throw new IllegalArgumentException("지원하지 않는 실전 방 옵션입니다.");
        }
        if (seats > maxOpenSeats) {
            throw new RealModeException(HttpStatus.BAD_REQUEST, "REAL_SEATS_LOCKED",
                    "선택한 좌석 수는 아직 열리지 않았습니다");
        }
    }
}
