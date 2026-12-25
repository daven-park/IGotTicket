package com.ticketing.backend.domain.real.service;

import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.service.ConcertService;
import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.real.config.RealPublicProperties;
import com.ticketing.backend.domain.real.dto.*;
import com.ticketing.backend.domain.real.dto.RealResultResponse.Outcome;
import com.ticketing.backend.domain.real.dto.RealResultResponse.ResultSeat;
import com.ticketing.backend.domain.real.entity.RealRoom;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import com.ticketing.backend.domain.real.entity.RealRoomStatus;
import com.ticketing.backend.domain.real.exception.RealModeException;
import com.ticketing.backend.domain.real.repository.RealRoomEntryRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import jakarta.persistence.EntityNotFoundException;
import org.hibernate.exception.ConstraintViolationException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

@Service
@Transactional(readOnly = true)
public class RealRoomService {

    private static final String ACTIVE_ROOM_CONSTRAINT = "uk_real_rooms_active_user";
    private static final int REAL_COUNT = 1;

    private final RealTemplateCatalog templates;
    private final RealRoomRepository rooms;
    private final RealRoomEntryRepository entries;
    private final ConcertRepository concerts;
    private final ConcertService concertService;
    private final Clock clock;
    private final PointsService points;
    private final RealBetService bets;
    private final boolean publicEnabled;

    public RealRoomService(RealTemplateCatalog templates, RealRoomRepository rooms, RealRoomEntryRepository entries,
                           ConcertRepository concerts, ConcertService concertService, @Qualifier("realClock") Clock clock,
                           RealPublicProperties publicRounds, PointsService points, RealBetService bets) {
        this.templates = templates;
        this.rooms = rooms;
        this.entries = entries;
        this.concerts = concerts;
        this.concertService = concertService;
        this.clock = clock;
        this.points = points;
        this.bets = bets;
        this.publicEnabled = publicRounds.enabled();
    }

    public RealTemplatesResponse listTemplates() {
        return templates.list();
    }

    @Transactional
    public RealRoomResponse createRoom(Long userId, RealRoomCreateRequest request) {
        RealTemplate template = templates.get(request.templateId());
        int seats = request.seatCount();
        int bots = request.botCount();
        int wait = request.waitMinutes() == null ? RealTemplateCatalog.DEFAULT_WAIT : request.waitMinutes();
        templates.validateOptions(seats, bots, wait);

        Instant now = clock.instant();
        bets.settleClosedRooms(rooms.closeExpiredForUser(userId, now), now);
        if (rooms.existsByUserIdAndStatusNot(userId, RealRoomStatus.CLOSED)) {
            throw activeRoomConflict();
        }

        long seed = ThreadLocalRandom.current().nextLong();
        RealMission mission = RealMission.fromSeed(seed);
        var concert = createConcert(template, mission, seats);

        var room = RealRoom.builder()
                .userId(userId).concertId(concert.id()).templateId(template.templateId())
                .seatCount(seats).botCount(bots).waitMinutes(wait).seed(seed)
                .targetRound(mission.round()).targetZone(mission.targetZone()).fallbackZone(mission.fallbackZone())
                .createdAt(now).build();
        try {
            return toResponse(rooms.saveAndFlush(room), template, now);
        } catch (DataIntegrityViolationException exception) {
            if (exception.getCause() instanceof ConstraintViolationException violation
                    && ACTIVE_ROOM_CONSTRAINT.equals(violation.getConstraintName())) {
                throw activeRoomConflict();
            }
            throw exception;
        }
    }

    public RealRoomResponse getRoom(Long userId, Long roomId) {
        RealRoom room = findRoom(userId, roomId);
        return toResponse(room, templates.get(room.getTemplateId()), clock.instant());
    }

    public Optional<RealRoomResponse> getActiveRoom(Long userId) {
        Instant now = clock.instant();
        return rooms.findByUserIdAndStatusNotAndExpiresAtAfter(userId, RealRoomStatus.CLOSED, now)
                .map(room -> toResponse(room, templates.get(room.getTemplateId()), now));
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public RealResultResponse getResult(Long userId, Long roomId) {
        RealRoom room = findRoom(userId, roomId);
        var entry = entries.findById(new RealRoomEntryId(roomId, userId)).orElse(null);

        int realCount = realCount(room);
        var mode = room.isPublic() ? room.getMode() : null;
        var pointsBySource = points.realPointsBySource(userId, roomId, room.isPublic());
        int pointsGranted = pointsBySource.values().stream().reduce(0, Math::addExact);
        if (entry != null && entry.getBookedAt() != null) {
            var booked = entry.getBookedSeat();
            var seat = booked == null
                    ? new ResultSeat(entry.getBookedSeatGrade(), entry.getBookedSeatSection(),
                            entry.getBookedSeatRow(), entry.getBookedSeatNumber())
                    : new ResultSeat(booked.getGrade(), booked.getSection(), booked.getSeatRow(), booked.getSeatNumber());
            return new RealResultResponse(Outcome.SUCCESS, entry.getClickMs(), entry.getQueuePosition(),
                    entry.getQueueTotal(), entry.getEstimatedQueueWaitSeconds(), realCount, room.getBotCount(), seat,
                    Duration.between(room.getOpenAt(), entry.getBookedAt()).toMillis(), mode, pointsGranted, pointsBySource);
        }

        boolean soldOut = (!room.isPublic() || room.getStatus() == RealRoomStatus.CLOSED)
                && (room.getConcertId() == null ? room.isArchivedSoldOut()
                        : concerts.getReferenceById(room.getConcertId()).getAvailableSeats() == 0);
        return new RealResultResponse(soldOut ? Outcome.SOLD_OUT : Outcome.NOT_FINISHED,
                entry == null ? null : entry.getClickMs(), entry == null ? null : entry.getQueuePosition(),
                entry == null ? null : entry.getQueueTotal(), entry == null ? null : entry.getEstimatedQueueWaitSeconds(),
                realCount, room.getBotCount(), null, null,
                mode, pointsGranted, pointsBySource);
    }

    private RealRoom findRoom(Long userId, Long roomId) {
        return rooms.findByIdAndUserId(roomId, userId)
                .or(() -> publicEnabled ? rooms.findById(roomId).filter(RealRoom::isPublic)
                        .filter(room -> entries.existsById(new RealRoomEntryId(roomId, userId))) : Optional.empty())
                .orElseThrow(() -> new EntityNotFoundException("실전 방을 찾을 수 없습니다."));
    }

    private RealRoomResponse toResponse(RealRoom room, RealTemplate template, Instant now) {
        return new RealRoomResponse(room.getId(), room.getConcertId(), room.statusAt(now),
                room.getOpenAt().toString(), room.getExpiresAt().toString(), briefing(room, template),
                room.isPublic() ? room.getMode() : null);
    }

    RealRoomResponse.Briefing briefing(RealRoom room, RealTemplate template) {
        int competitors = room.isPublic() && room.getRealCount() == null
                ? RealRoundLifecycle.TARGET_PARTICIPANTS : realCount(room) + room.getBotCount();
        return new RealRoomResponse.Briefing(template, room.getTargetRound(), room.getTargetZone(),
                room.getFallbackZone(), room.getSeatCount(), competitors);
    }

    int realCount(RealRoom room) {
        if (!room.isPublic()) {
            return REAL_COUNT;
        }
        Integer frozenCount = room.getRealCount();
        return frozenCount == null ? entries.countParticipants(room.getId()) : frozenCount;
    }

    ConcertResponse createConcert(RealTemplate template, RealMission mission, int seats) {
        var startsAt = OffsetDateTime.parse(template.rounds().get(mission.round() - 1).startsAt());
        var request = new ConcertCreateRequest(template.title(), template.artist(), template.venue(),
                startsAt.toLocalDateTime(), 121000, template.imageUrl(), ConcertStatus.AVAILABLE, seatPlan(seats));
        return concertService.createConcert(request, ConcertKind.REAL);
    }

    private List<SeatPlanRequest> seatPlan(int seats) {
        int seatsPerRow = seats == 300 ? 10 : 20;
        int sectionSeats = seats * 15 / 100;
        return List.of(
                new SeatPlanRequest("VIP", SeatGrade.VIP, 165000, seats / 10, seatsPerRow),
                new SeatPlanRequest("A", SeatGrade.R, 143000, sectionSeats, seatsPerRow),
                new SeatPlanRequest("B", SeatGrade.R, 143000, sectionSeats, seatsPerRow),
                new SeatPlanRequest("C", SeatGrade.R, 143000, sectionSeats, seatsPerRow),
                new SeatPlanRequest("D", SeatGrade.R, 143000, sectionSeats, seatsPerRow),
                new SeatPlanRequest("E", SeatGrade.S, 121000, sectionSeats, seatsPerRow),
                new SeatPlanRequest("F", SeatGrade.S, 121000, sectionSeats, seatsPerRow));
    }

    private RealModeException activeRoomConflict() {
        return new RealModeException(HttpStatus.CONFLICT, "REAL_ROOM_ACTIVE", "이미 활성 실전 방이 있습니다.");
    }
}
