package com.ticketing.backend.domain.practice.service;

import com.ticketing.backend.domain.practice.dto.PracticeRankingEntry;
import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.dto.PracticeRankingResponse;
import com.ticketing.backend.domain.practice.dto.PracticeRecordResponse;
import com.ticketing.backend.domain.practice.entity.PracticeBest;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository.RankedRecord;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
@Transactional(readOnly = true)
public class PracticeQueryService {
    private static final ZoneId KST = ZoneId.of("Asia/Seoul");

    private final PracticeBestRepository bests;
    private final RankingNames users;
    private final Clock clock;

    public PracticeQueryService(PracticeBestRepository bests, RankingNames users, @Qualifier("practiceClock") Clock clock) {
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
        return getRanking(query, null);
    }

    private PracticeRankingResponse publicBestRanking(PracticeRankingQuery query, Instant generatedAt, LocalDateTime since) {
        var ranked = bests.findRanking(query.mode(), query.siteId(), query.venueId(), since, query.limit());
        Map<Long, String> names = Map.of();
        if (!ranked.isEmpty()) {
            var userIds = ranked.stream().map(PracticeBest::getUserId).toList();
            names = users.publicNames(userIds);
        }
        var entries = new ArrayList<PracticeRankingEntry>();
        for (PracticeBest best : ranked) {
            entries.add(new PracticeRankingEntry(entries.size() + 1, names.getOrDefault(best.getUserId(), "탈퇴한 사용자"),
                    best.getReachedRound(), best.getTotalMs()));
        }
        return new PracticeRankingResponse(query.mode(), query.siteId(), query.venueId(), query.period(), generatedAt, entries);
    }

    public PracticeRankingResponse getRanking(PracticeRankingQuery query, Long userId) {
        Instant generatedAt = clock.instant();
        if (query.period().equals("WEEK_KST")) {
            var monday = generatedAt.atZone(KST).toLocalDate().with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
            var since = LocalDateTime.ofInstant(monday.atStartOfDay(KST).toInstant(), clock.getZone());
            var until = LocalDateTime.ofInstant(generatedAt.truncatedTo(ChronoUnit.MICROS), clock.getZone());
            var ranked = bests.findWeeklyRanking(query.mode(), query.siteId(), query.venueId(),
                    since, until, query.limit(), userId);
            return rankingResponse(query, generatedAt, ranked, userId);
        }
        var since = periodStart(query.period(), generatedAt);
        if (userId == null) return publicBestRanking(query, generatedAt, since);

        var ranked = bests.findRankingWithUser(query.mode(), query.siteId(), query.venueId(), since, query.limit(), userId);
        return rankingResponse(query, generatedAt, ranked, userId);
    }

    private PracticeRankingResponse rankingResponse(PracticeRankingQuery query, Instant generatedAt,
                                                    List<RankedRecord> ranked, Long userId) {
        var topIds = ranked.stream().filter(row -> row.getRank() <= query.limit()).map(RankedRecord::getUserId).toList();
        var names = topIds.isEmpty() ? Map.<Long, String>of() : users.publicNames(topIds);
        var entries = new ArrayList<PracticeRankingEntry>();
        PracticeRankingEntry me = null;
        for (var row : ranked) {
            boolean inTop = row.getRank() <= query.limit();
            var rowNames = inTop ? names : users.publicNames(List.of(row.getUserId()));
            var entry = new PracticeRankingEntry(row.getRank(), rowNames.getOrDefault(row.getUserId(), "탈퇴한 사용자"),
                    row.getReachedRound(), row.getTotalMs());
            if (inTop) entries.add(entry);
            if (row.getUserId().equals(userId)) me = entry;
        }
        return new PracticeRankingResponse(query.mode(), query.siteId(), query.venueId(), query.period(), generatedAt, entries, me);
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
