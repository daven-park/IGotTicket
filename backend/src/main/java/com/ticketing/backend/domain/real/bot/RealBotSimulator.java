package com.ticketing.backend.domain.real.bot;

import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.service.BookingService;
import com.ticketing.backend.domain.queue.dto.QueueExitRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.global.exception.BookingConflictException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.persistence.EntityNotFoundException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SplittableRandom;
import java.util.UUID;
import java.util.concurrent.ConcurrentLinkedQueue;

@Slf4j
@Component
class RealBotSimulator {

    private static final int MAX_CLICKS_PER_TICK = 128;
    private static final int MAX_BOOKINGS_PER_TICK = 16;
    private static final long ADMISSION_POLL_MS = 100;

    private final RealBotRoomStore store;
    private final QueueService queue;
    private final BookingService booking;
    private final StringRedisTemplate redis;
    private final MeterRegistry metrics;

    private final ConcurrentLinkedQueue<RealBotRoomStore.Room> openedPublicRounds = new ConcurrentLinkedQueue<>();

    // Only the dedicated scheduler thread advances simulation state.
    private final Map<Long, RoomRun> runs = new LinkedHashMap<>();
    private final Map<Long, Instant> discovered = new HashMap<>();
    private Instant nextDiscovery = Instant.MIN;

    RealBotSimulator(RealBotRoomStore store, QueueService queue, BookingService booking,
                     StringRedisTemplate redis, MeterRegistry metrics) {
        this.store = store;
        this.queue = queue;
        this.booking = booking;
        this.redis = redis;
        this.metrics = metrics;
    }

    @TransactionalEventListener
    public void startPublicRound(PublicRoundOpened opened) {
        openedPublicRounds.add(new RealBotRoomStore.Room(opened.id(), opened.concertId(), opened.seatCount(),
                opened.botCount(), opened.seed(), opened.openAt()));
    }

    Instant tick(Instant now) {
        RealBotRoomStore.Room opened;
        while ((opened = openedPublicRounds.poll()) != null) {
            runs.put(opened.id(), new RoomRun(opened));
        }
        if (!now.isBefore(nextDiscovery)) {
            nextDiscovery = now.plusSeconds(1);
            try {
                discover(now);
            } catch (RuntimeException e) {
                event("error");
                log.warn("Real bot room discovery failed: {}", e.getClass().getSimpleName());
            }
        }

        runs.values().removeIf(run -> {
            try {
                return advance(run, now);
            } catch (RuntimeException e) {
                run.retryAt = now.plusSeconds(1);
                event("error");
                log.warn("Real bot simulation failed for room {}: {}", run.room.id(), e.getClass().getSimpleName());
                return false;
            }
        });

        Instant next = nextDiscovery;
        for (RoomRun run : runs.values()) {
            Instant due = run.nextDeadline();
            if (due.isBefore(next)) {
                next = due;
            }
        }
        return next.isBefore(now) ? now : next;
    }

    private void discover(Instant now) {
        discovered.values().removeIf(until -> !until.isAfter(now));
        for (var room : store.findStartingRooms(now)) {
            if (discovered.putIfAbsent(room.id(), room.openAt().plusSeconds(ClickRank.W)) == null) {
                runs.put(room.id(), new RoomRun(room));
            }
        }
    }

    private boolean advance(RoomRun run, Instant now) {
        if (now.isBefore(run.retryAt) || now.isBefore(run.room.openAt())) {
            return false;
        }

        long elapsedMs = Duration.between(run.room.openAt(), now).toMillis();
        boolean clickDue = run.nextClick < run.clickTimes.length && run.clickTimes[run.nextClick] <= elapsedMs;
        boolean pollDue = !run.sessions.isEmpty() && !now.isBefore(run.nextPoll);
        if (!clickDue && !pollDue) {
            return false;
        }

        var state = store.findState(run.room.id(), now);
        if (!state.active()) {
            run.nextClick = run.clickTimes.length;
            leaveQueue(run, true);
            return true;
        }

        boolean soldOut = state.availableSeats() == 0;
        if (clickDue) {
            enterDueBots(run, elapsedMs);
        }
        if (pollDue) {
            run.nextPoll = now.plusMillis(ADMISSION_POLL_MS);
            soldOut = soldOut || bookReadyBots(run, now);
        }
        if (soldOut || pollDue) {
            leaveQueue(run, soldOut);
        }
        return run.nextClick == run.clickTimes.length && run.sessions.isEmpty();
    }

    private void enterDueBots(RoomRun run, long elapsedMs) {
        if (run.botIds == null) {
            int desired = Math.min(run.room.seatCount(), run.room.botCount());
            run.botIds = store.findBotIds(desired);
            if (run.botIds.size() < desired) {
                log.warn("Real bot account pool has {} accounts for {} places in room {}",
                        run.botIds.size(), desired, run.room.id());
            }
        }

        int batchEnd = Math.min(run.clickTimes.length, run.nextClick + MAX_CLICKS_PER_TICK);
        while (run.nextClick < batchEnd && run.clickTimes[run.nextClick] <= elapsedMs) {
            // The fastest bots are eligible to book, so queue-only bots cannot occupy their READY slots.
            boolean canBook = run.nextClick < run.botIds.size();
            long memberId = canBook ? run.botIds.get(run.nextClick) : -(run.nextClick + 1L);
            var entered = queue.enterBot(memberId, run.room.concertId());
            run.sessions.put(entered.uuid(), new BotSession(memberId, canBook));
            run.nextClick++;
            event("entered");
        }
    }

    private boolean bookReadyBots(RoomRun run, Instant now) {
        Set<String> ready = redis.opsForSet().members(QueueRedisKeys.active(run.room.concertId()));
        if (ready == null || ready.isEmpty()) {
            return false;
        }

        List<Long> seats = null;
        int attempts = 0;
        for (var entry : run.sessions.entrySet()) {
            BotSession bot = entry.getValue();
            if (!bot.canBook || bot.leaving || !ready.contains(entry.getKey().toString())) {
                continue;
            }
            if (seats == null) {
                seats = new ArrayList<>(store.findAvailableSeats(run.room.concertId()));
            }
            if (seats.isEmpty() || attempts == MAX_BOOKINGS_PER_TICK) {
                break;
            }

            // Leave after one attempt even if the seat was taken concurrently.
            var state = store.findState(run.room.id(), now);
            if (!state.active() || state.availableSeats() == 0) {
                return state.active();
            }
            int seatIndex = run.seatsRandom.nextInt(seats.size());
            long seatId = seats.get(seatIndex);
            seats.set(seatIndex, seats.getLast());
            seats.removeLast();
            bot.leaving = true;
            attempts++;
            try {
                var booked = booking.createBotBooking(bot.memberId, new BookingCreateRequest(run.room.concertId(), seatId));
                event("booked");
                if (booked.concert().availableSeats() == 0) {
                    return true;
                }
            } catch (BookingConflictException ignored) {
                event("conflict");
            } catch (RuntimeException e) {
                event("error");
                log.warn("Real bot booking failed for room {}: {}", run.room.id(), e.getClass().getSimpleName());
            }
        }
        return false;
    }

    private void leaveQueue(RoomRun run, boolean all) {
        var sessions = run.sessions.entrySet().iterator();
        while (sessions.hasNext()) {
            var session = sessions.next();
            var bot = session.getValue();
            if (!all && !bot.leaving) {
                continue;
            }

            var principal = AuthenticatedUser.fromClaims(bot.memberId, "real-bot@bots.invalid", "BOT");
            var caller = UsernamePasswordAuthenticationToken.authenticated(principal, null, principal.getAuthorities());
            try {
                queue.exit(caller, new QueueExitRequest(session.getKey()));
                event("left");
            } catch (EntityNotFoundException ignored) {
                // The admission scheduler may already have expired the session.
            }
            sessions.remove();
        }
    }

    private void event(String outcome) {
        metrics.counter("ticketing.real.bot.events", "outcome", outcome).increment();
    }

    private static final class RoomRun {
        private final RealBotRoomStore.Room room;
        private final long[] clickTimes;
        private final SplittableRandom seatsRandom;
        private final Map<UUID, BotSession> sessions = new LinkedHashMap<>();
        private List<Long> botIds;
        private int nextClick;
        private Instant nextPoll = Instant.MIN;
        private Instant retryAt = Instant.MIN;

        private RoomRun(RealBotRoomStore.Room room) {
            this.room = room;
            this.clickTimes = ClickRank.clickTimes(room.seed(), room.botCount());
            this.seatsRandom = new SplittableRandom(room.seed());
        }

        private Instant nextDeadline() {
            Instant due = nextClick < clickTimes.length
                    ? room.openAt().plusMillis(clickTimes[nextClick]) : Instant.MAX;
            if (!sessions.isEmpty() && nextPoll.isBefore(due)) {
                due = nextPoll;
            }
            return due.isBefore(retryAt) ? retryAt : due;
        }
    }

    private static final class BotSession {
        private final long memberId;
        private final boolean canBook;
        private boolean leaving;

        private BotSession(long memberId, boolean canBook) {
            this.memberId = memberId;
            this.canBook = canBook;
        }
    }
}
