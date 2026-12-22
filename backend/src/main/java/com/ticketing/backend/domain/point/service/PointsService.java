package com.ticketing.backend.domain.point.service;

import com.ticketing.backend.domain.point.dto.MonthlyBetRanking;
import com.ticketing.backend.domain.point.dto.PointGrant;
import com.ticketing.backend.domain.point.dto.PointsSummary;
import com.ticketing.backend.domain.point.entity.PointSourceType;
import com.ticketing.backend.domain.point.repository.PointLedgerRepository;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.entity.PracticeResult;
import com.ticketing.backend.domain.practice.service.PracticePointsHook;
import com.ticketing.backend.domain.real.entity.RealBet;
import com.ticketing.backend.global.response.PageResponse;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import static com.ticketing.backend.domain.point.entity.PointSourceType.CHALLENGE;
import static com.ticketing.backend.domain.point.entity.PointSourceType.REAL_PERSONAL;
import static com.ticketing.backend.domain.point.entity.PointSourceType.REAL_PUBLIC_JOIN;
import static com.ticketing.backend.domain.point.entity.PointSourceType.REAL_PUBLIC_SUCCESS;

@Service
@Transactional(readOnly = true)
public class PointsService implements PracticePointsHook {

    private static final int CHALLENGE_CAP = 300;
    private static final int PERSONAL_CAP = 5;
    private static final int MAX_HISTORY_SIZE = 50;
    private static final ZoneId SEOUL = ZoneId.of("Asia/Seoul");

    private final PointLedgerRepository ledger;
    private final Clock clock;

    public PointsService(PointLedgerRepository ledger, @Qualifier("pointsClock") Clock clock) {
        this.ledger = ledger;
        this.clock = clock;
    }

    @Override
    @Transactional
    public PracticeResultResponse recordChallenge(Long userId, PracticeResult result, PracticeResultRequest request,
                                                  boolean bestUpdated) {
        int amount = grantChallenge(userId, result.getId(), request.reachedRound(), request.submissionId());
        return new PracticeResultResponse(result.getId(), bestUpdated, amount);
    }

    @Transactional
    public int grantChallenge(long userId, long resultId, int reachedRound, String submissionId) {
        return grantChallenge(userId, resultId, reachedRound, submissionId, "core");
    }

    @Transactional
    public int grantGameChallenge(long userId, long resultId, int reachedRound, String submissionId) {
        return grantChallenge(userId, resultId, reachedRound, submissionId, "game");
    }

    private int grantChallenge(long userId, long resultId, int reachedRound, String submissionId,
                               String sourceService) {
        ledger.lockUser(userId);
        String key = submissionId == null ? "challenge:" + sourceService + ":" + userId + ":" + resultId
                : "challenge:" + userId + ":" + submissionId.toLowerCase(Locale.ROOT);
        var existing = ledger.findByUserIdAndSourceKey(userId, key);
        if (submissionId == null && existing.isEmpty()) {
            existing = ledger.findByUserIdAndSourceKey(userId, "challenge:" + resultId);
        }
        if (existing.isPresent()) {
            return existing.get().getAmount();
        }
        var day = today();
        int remaining = CHALLENGE_CAP - ledger.challengeGranted(userId, day.start(), day.end());
        int amount = Math.min(reachedRound * 10, remaining);
        if (amount <= 0) {
            return 0;
        }
        return ledger.insertGrant(userId, amount, CHALLENGE.name(), key, day.at()) * amount;
    }

    // The caller holds the room lock and invokes this on the first successful booking.
    @Transactional(propagation = Propagation.MANDATORY)
    public void grantPersonalSuccess(long userId, long roomId, int queuePosition, int botCount, int seatCount) {
        ledger.lockUser(userId);
        var day = today();
        if (ledger.personalPaidRounds(userId, day.start(), day.end()) >= PERSONAL_CAP) {
            return;
        }
        int competitors = botCount + 1;
        // Store the multiplier in hundredths so both floors use exact integer arithmetic.
        int multiplier = Math.min(200, 100 + 5 * competitors / seatCount);
        int amount = (50 + rankBonus(queuePosition, competitors)) * multiplier / 100;
        ledger.insertGrant(userId, amount, REAL_PERSONAL.name(), personalKey(roomId, userId), day.at());
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public void grantPublicSuccess(long userId, long roundId, int queuePosition, int competitors) {
        int amount = 100 + 2 * rankBonus(queuePosition, competitors);
        ledger.insertGrant(userId, amount, REAL_PUBLIC_SUCCESS.name(), roundKeyPrefix(roundId) + userId + ":success",
                now());
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public void grantPublicJoin(long roundId) {
        ledger.insertRoundJoinGrants(roundId, roundKeyPrefix(roundId), now());
    }

    public Map<PointSourceType, Integer> realPointsBySource(long userId, long roomId, boolean publicRound) {
        String prefix = roundKeyPrefix(roomId) + userId;
        var keys = publicRound ? List.of(prefix + ":success", prefix + ":join") : List.of(personalKey(roomId, userId));
        var grants = new EnumMap<PointSourceType, Integer>(PointSourceType.class);
        grants.put(REAL_PERSONAL, 0);
        grants.put(REAL_PUBLIC_SUCCESS, 0);
        grants.put(REAL_PUBLIC_JOIN, 0);
        for (var entry : ledger.findByUserIdAndSourceKeyIn(userId, keys)) {
            grants.computeIfPresent(entry.getSourceType(), (type, total) -> Math.addExact(total, entry.getAmount()));
        }
        return Map.copyOf(grants);
    }

    public PointsSummary summary(long userId) {
        var day = today();
        var totals = ledger.summarize(userId, day.start(), day.end());
        return new PointsSummary(totals.getBalance(), new PointsSummary.Today(
                totals.getChallengeGranted(), CHALLENGE_CAP, totals.getPersonalPaidRounds(), PERSONAL_CAP,
                totals.getBetsPlaced(), RealBet.DAILY_CAP, totals.getGameGranted()));
    }

    public MonthlyBetRanking monthlyBetRanking(long userId, long limit) {
        if (limit < 1) {
            throw new IllegalArgumentException("월간 배수 도전 랭킹의 크기는 양의 정수여야 합니다.");
        }
        var month = YearMonth.from(clock.instant().atZone(SEOUL));
        var start = month.atDay(1).atStartOfDay(SEOUL).toInstant();
        var end = month.plusMonths(1).atDay(1).atStartOfDay(SEOUL).toInstant();
        var items = new ArrayList<MonthlyBetRanking.Item>();
        MonthlyBetRanking.Item me = null;
        for (var win : ledger.monthlyBetWins(userId, start, end, limit)) {
            var item = new MonthlyBetRanking.Item(win.getRank(), win.getNickname(), win.getWins(), win.getWonPoints());
            if (win.getRank() <= limit) {
                items.add(item);
            }
            if (win.getUserId() == userId) {
                me = item;
            }
        }
        return new MonthlyBetRanking(month.toString(), items, me);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public PageResponse<PointGrant> history(long userId, int page, int size) {
        if (page < 0 || size < 1 || size > MAX_HISTORY_SIZE) {
            throw new IllegalArgumentException("포인트 이력 페이지는 0 이상, 크기는 1~50이어야 합니다.");
        }
        var request = PageRequest.of(page, size);
        long count = ledger.countByUserId(userId);
        var grants = ledger.history(userId, size, request.getOffset()).stream()
                .map(grant -> new PointGrant(grant.getAmount(), grant.getSourceType(), grant.getCreatedAt().toString()))
                .toList();
        return PageResponse.from(new PageImpl<>(grants, request, count));
    }

    private static int rankBonus(int position, int competitors) {
        long percentile = Math.ceilDiv(100L * position, competitors);
        if (percentile <= 1) {
            return 100;
        }
        if (percentile <= 10) {
            return 50;
        }
        if (percentile <= 30) {
            return 20;
        }
        return 0;
    }

    private Instant now() {
        return clock.instant().truncatedTo(ChronoUnit.MICROS);
    }

    private Day today() {
        Instant at = now();
        var date = at.atZone(SEOUL).toLocalDate();
        return new Day(at, date.atStartOfDay(SEOUL).toInstant(), date.plusDays(1).atStartOfDay(SEOUL).toInstant());
    }

    private static String personalKey(long roomId, long userId) {
        return "real:" + roomId + ":" + userId;
    }

    private static String roundKeyPrefix(long roundId) {
        return "round:" + roundId + ":";
    }

    private record Day(Instant at, Instant start, Instant end) {}
}
