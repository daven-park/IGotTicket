package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.real.config.RealPublicProperties;
import com.ticketing.backend.domain.real.dto.RealPublicRound;
import com.ticketing.backend.domain.real.dto.RealRoundRanking;
import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.util.ArrayList;
import java.util.Optional;

@Service
@Transactional(readOnly = true)
public class RealRoundService {

    private final RealRoomRepository rooms;
    private final RealRoomEntryRepository entries;
    private final RealRoomService roomService;
    private final RealTemplateCatalog templates;
    private final RealPublicProperties settings;
    private final Clock clock;

    public RealRoundService(RealRoomRepository rooms, RealRoomEntryRepository entries, RealRoomService roomService,
                            RealTemplateCatalog templates, RealPublicProperties settings,
                            @Qualifier("realClock") Clock clock) {
        this.rooms = rooms;
        this.entries = entries;
        this.roomService = roomService;
        this.templates = templates;
        this.settings = settings;
        this.clock = clock;
    }

    public Optional<RealPublicRound> next(Long userId) {
        requireEnabled();
        var now = clock.instant();
        return rooms.findNextPublicRound(RealRoomStatus.WAITING, now)
                .or(() -> rooms.findNextPublicRound(RealRoomStatus.OPEN, now))
                .map(room -> response(room, userId));
    }

    @Transactional
    public RealPublicRound join(Long roundId, Long userId) {
        requireEnabled();
        RealRoom room = rooms.lockPublicRound(roundId).orElseThrow(this::roundNotFound);
        var now = clock.instant();
        if (room.statusAt(now) == RealRoomStatus.CLOSED) {
            throw RealRoomStateService.closedRoom();
        }
        if (room.getStatus() == RealRoomStatus.OPEN || !now.isBefore(room.getOpenAt())) {
            throw new RealModeException(HttpStatus.CONFLICT, "REAL_ROUND_JOIN_CLOSED", "이미 열린 공용 회차입니다.");
        }
        entries.join(roundId, userId);
        return response(room, userId);
    }

    public RealRoundRanking ranking(Long roundId, Long userId, int limit) {
        requireEnabled();
        requirePositiveLimit(limit);
        RealRoom room = rooms.findById(roundId).filter(RealRoom::isPublic).orElseThrow(this::roundNotFound);
        return ranking(room, userId, limit);
    }

    public Optional<RealRoundRanking> lastRanking(Long userId, int limit) {
        requireEnabled();
        requirePositiveLimit(limit);
        return rooms.findLastClosedPublicRound().map(room -> ranking(room, userId, limit));
    }

    private RealRoundRanking ranking(RealRoom room, Long userId, int limit) {
        var secured = entries.findSecuredParticipants(room.getId());
        var items = new ArrayList<RealRoundRanking.Item>(Math.min(secured.size(), limit));
        RealRoundRanking.Rank me = null;
        for (int index = 0; index < secured.size(); index++) {
            var participant = secured.get(index);
            int rank = index + 1;
            if (index < limit) {
                items.add(new RealRoundRanking.Item(rank, participant.getClickMs(), participant.getTotalMs(),
                        participant.getNickname()));
            }
            if (userId == participant.getUserId()) {
                me = new RealRoundRanking.Rank(rank, participant.getClickMs(), participant.getTotalMs());
            }
        }
        return new RealRoundRanking(secured.size(), roomService.realCount(room), items, me);
    }

    private RealPublicRound response(RealRoom room, Long userId) {
        return new RealPublicRound(room.getId(), room.getStatus(), room.getOpenAt().toString(),
                roomService.briefing(room, templates.get(room.getTemplateId())),
                entries.countParticipants(room.getId()), entries.existsById(new RealRoomEntryId(room.getId(), userId)));
    }

    private void requireEnabled() {
        if (!settings.enabled()) {
            throw roundNotFound();
        }
    }

    private EntityNotFoundException roundNotFound() {
        return new EntityNotFoundException("공용 회차를 찾을 수 없습니다.");
    }

    private void requirePositiveLimit(int limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("랭킹 조회 개수는 양수여야 합니다.");
        }
    }
}
