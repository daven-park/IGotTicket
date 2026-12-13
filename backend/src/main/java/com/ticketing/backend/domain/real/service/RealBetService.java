package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.point.entity.PointSourceType;
import com.ticketing.backend.domain.point.repository.PointLedgerRepository;
import com.ticketing.backend.domain.real.dto.RealBetResponse;
import com.ticketing.backend.domain.real.entity.RealBet;
import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.domain.real.repository.RealBetRepository;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Optional;

@Service
public class RealBetService {

    private static final ZoneId SEOUL = ZoneId.of("Asia/Seoul");

    private final RealRoomRepository rooms;
    private final RealRoomEntryRepository entries;
    private final RealBetRepository bets;
    private final PointLedgerRepository ledger;
    private final Clock clock;

    public RealBetService(RealRoomRepository rooms, RealRoomEntryRepository entries, RealBetRepository bets,
                          PointLedgerRepository ledger, @Qualifier("realClock") Clock clock) {
        this.rooms = rooms;
        this.entries = entries;
        this.bets = bets;
        this.ledger = ledger;
        this.clock = clock;
    }

    @Transactional
    public RealBetResponse place(long roomId, long userId, RealBet.Target target, int stake) {
        var room = rooms.lockRoom(roomId).orElseThrow(this::roomNotFound);
        requireMembership(room, userId);
        if (!rooms.hasRealConcertAndHumanPlayer(room.getConcertId(), userId)) {
            throw roomNotFound();
        }
        ledger.lockUser(userId);
        Instant now = clock.instant().truncatedTo(ChronoUnit.MICROS);
        if (room.getStatus() != RealRoomStatus.WAITING || !now.isBefore(room.getOpenAt())
                || !now.isBefore(room.getExpiresAt())) {
            throw new RealModeException(HttpStatus.CONFLICT, "REAL_BET_CLOSED", "배수 도전 등록이 마감되었습니다.");
        }
        if (!room.isPublic() && (room.getSeatCount() > 500 || room.getBotCount() < 1000)) {
            throw new RealModeException(HttpStatus.BAD_REQUEST, "REAL_BET_DIFFICULTY_LOCKED",
                    "개인 방의 난이도 조건을 충족해야 합니다.");
        }
        if (bets.existsByUserIdAndRoomId(userId, roomId)) {
            throw new RealModeException(HttpStatus.CONFLICT, "REAL_BET_DUPLICATE", "이미 배수 도전을 등록했습니다.");
        }

        var date = now.atZone(SEOUL).toLocalDate();
        var totals = ledger.summarize(userId, date.atStartOfDay(SEOUL).toInstant(),
                date.plusDays(1).atStartOfDay(SEOUL).toInstant());
        if (totals.getBetsPlaced() >= RealBet.DAILY_CAP) {
            throw new RealModeException(HttpStatus.TOO_MANY_REQUESTS, "REAL_BET_DAILY_LIMIT",
                    "오늘 배수 도전 한도를 모두 사용했습니다.");
        }
        if (stake < 10 || stake > Math.min(500, totals.getBalance() / 5)) {
            throw new RealModeException(HttpStatus.BAD_REQUEST, "REAL_BET_INVALID", "도전 금액이 허용 범위를 벗어났습니다.");
        }

        var bet = bets.save(new RealBet(userId, roomId, target, stake, now));
        writeLedger(bet, -stake, PointSourceType.BET_STAKE, "stake", now);
        return RealBetResponse.from(bet);
    }

    @Transactional(readOnly = true)
    public Optional<RealBetResponse> myBet(long roomId, long userId) {
        requireMembership(rooms.findById(roomId).orElseThrow(this::roomNotFound), userId);
        if (!rooms.isHumanPlayer(userId)) {
            throw roomNotFound();
        }
        return bets.findByUserIdAndRoomId(userId, roomId).map(RealBetResponse::from);
    }

    // The booking transaction already holds the same room lock as placement.
    @Transactional(propagation = Propagation.MANDATORY)
    public void settleBooking(RealRoom room, long userId, int position, Instant bookedAt) {
        int competitors = room.isPublic() ? RealRoundLifecycle.TARGET_PARTICIPANTS : room.getBotCount() + 1;
        bets.findByUserIdAndRoomIdAndStatus(userId, room.getId(), RealBet.Status.PLACED).ifPresent(bet -> {
            boolean won = bet.getTarget().qualifies(position, competitors);
            Instant at = bookedAt.truncatedTo(ChronoUnit.MICROS);
            bet.settle(won, at);
            if (won) {
                writeLedger(bet, bet.payout(), PointSourceType.BET_WIN, "win", at);
            }
        });
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public void settleClosedRooms(List<Long> roomIds, Instant at) {
        if (!roomIds.isEmpty()) {
            bets.settleOpenBetsAsLost(roomIds, at.truncatedTo(ChronoUnit.MICROS));
        }
    }

    private void writeLedger(RealBet bet, int amount, PointSourceType source, String suffix, Instant at) {
        if (ledger.insertGrant(bet.getUserId(), amount, source.name(), "bet:" + bet.getId() + ":" + suffix, at) != 1) {
            throw new IllegalStateException("도전 원장을 기록하지 못했습니다.");
        }
    }

    private void requireMembership(RealRoom room, long userId) {
        boolean participant = room.isPublic()
                ? entries.existsById(new RealRoomEntryId(room.getId(), userId))
                : Long.valueOf(userId).equals(room.getUserId());
        if (!participant) {
            throw roomNotFound();
        }
    }

    private EntityNotFoundException roomNotFound() {
        return new EntityNotFoundException("실전 방을 찾을 수 없습니다.");
    }
}
