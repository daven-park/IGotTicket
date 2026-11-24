package com.ticketing.backend.domain.practice.service;

import com.ticketing.backend.domain.practice.dto.PracticeRankingEntry;
import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.dto.PracticeRankingResponse;
import com.ticketing.backend.domain.practice.dto.PracticeRecordResponse;
import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.user.repository.UserRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

@Service
@Transactional(readOnly = true)
public class PracticeQueryService {
    private final PracticeBestRepository bests;
    private final UserRepository users;
    private final Clock clock;

    public PracticeQueryService(PracticeBestRepository bests, UserRepository users, @Qualifier("practiceClock") Clock clock) {
        this.bests = bests;
        this.users = users;
        this.clock = clock;
    }

    public Map<String, PracticeRecordResponse> getMyRecords(Long userId) {
        Map<String, PracticeRecordResponse> records = new LinkedHashMap<>();
        for (PracticeBest best : bests.findAllByUserId(userId)) {
            String venue = best.getVenueId() == null ? "all" : best.getVenueId();
            String key = best.getMode() + ":" + best.getSiteId() + ":" + venue;
            records.put(key, PracticeRecordResponse.from(best));
        }
        return Map.copyOf(records);
    }

    public PracticeRankingResponse getRanking(PracticeRankingQuery query) {
        Instant generatedAt = clock.instant();
        var ranked = bests.findRanking(query.mode(), query.siteId(), query.venueId(), periodStart(query.period(), generatedAt), query.limit());
        Map<Long, String> names = new HashMap<>();
        if (!ranked.isEmpty()) {
            var userIds = ranked.stream().map(PracticeBest::getUserId).toList();
            users.findAllById(userIds).forEach(user -> names.put(user.getId(), user.getName()));
        }
        var entries = new ArrayList<PracticeRankingEntry>();
        for (PracticeBest best : ranked) {
            entries.add(new PracticeRankingEntry(entries.size() + 1, names.getOrDefault(best.getUserId(), "탈퇴한 사용자"),
                    best.getReachedRound(), best.getTotalMs()));
        }
        return new PracticeRankingResponse(query.mode(), query.siteId(), query.venueId(), query.period(), generatedAt, entries);
    }

    private LocalDateTime periodStart(String period, Instant generatedAt) {
        if (period.equals("ALL")) return null;
        var date = generatedAt.atOffset(ZoneOffset.UTC).toLocalDate();
        if (period.equals("WEEKLY")) date = date.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
        // 기존 @UpdateTimestamp의 TIMESTAMP 값은 JVM 로컬 시각이므로 UTC 경계를 그 저장 시간대로 변환한다.
        Instant utcStart = date.atStartOfDay().toInstant(ZoneOffset.UTC);
        return LocalDateTime.ofInstant(utcStart, clock.getZone());
    }
}
