package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.global.exception.ReservationUnavailableException;
import io.micrometer.core.instrument.MeterRegistry;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.List;

@Service
@Slf4j
public class SeatReservationService {

    private static final String KEY_PREFIX = "booking:seat-reservation:";
    private static final String PENDING_PREFIX = "PENDING:";
    private static final String CONFIRMED_PREFIX = "CONFIRMED:";

    private static final DefaultRedisScript<Long> ACQUIRE_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('SET', KEYS[1], ARGV[1], 'NX', 'EX', ARGV[2]) then
              return 1
            end
            return 0
            """, Long.class);

    private static final DefaultRedisScript<Long> CONFIRM_SCRIPT = new DefaultRedisScript<>("""
            local current = redis.call('GET', KEYS[1])
            if current == ARGV[1] then
              redis.call('SET', KEYS[1], ARGV[2])
              return 1
            end
            if not current then
              if redis.call('SET', KEYS[1], ARGV[2], 'NX') then
                return 1
              end
            end
            return 0
            """, Long.class);

    private static final DefaultRedisScript<Long> RELEASE_PENDING_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('GET', KEYS[1]) == ARGV[1] then
              return redis.call('DEL', KEYS[1])
            end
            return 0
            """, Long.class);

    private static final DefaultRedisScript<Long> RELEASE_CONFIRMED_SCRIPT = new DefaultRedisScript<>("""
            local current = redis.call('GET', KEYS[1])
            if current and string.sub(current, 1, string.len(ARGV[1])) == ARGV[1] then
              return redis.call('DEL', KEYS[1])
            end
            return 0
            """, Long.class);

    private final StringRedisTemplate redisTemplate;
    private final MeterRegistry meterRegistry;
    private final Duration reservationTtl;

    public SeatReservationService(
            StringRedisTemplate redisTemplate,
            MeterRegistry meterRegistry,
            @org.springframework.beans.factory.annotation.Value("${booking.reservation.ttl:90s}") Duration reservationTtl
    ) {
        this.redisTemplate = redisTemplate;
        this.meterRegistry = meterRegistry;
        this.reservationTtl = reservationTtl;
    }

    public Reservation tryReserve(Long seatId, Long userId) {
        String pendingValue = pendingValue(userId);
        try {
            Long result = redisTemplate.execute(
                    ACQUIRE_SCRIPT,
                    List.of(key(seatId)),
                    pendingValue,
                    String.valueOf(Math.max(1, reservationTtl.toSeconds()))
            );

            if (Long.valueOf(1L).equals(result)) {
                count("acquired");
                return new Reservation(seatId, pendingValue, confirmedValue(userId));
            }

            count("rejected");
            return null;
        } catch (DataAccessException e) {
            count("unavailable");
            throw new ReservationUnavailableException("좌석 선점 시스템에 연결할 수 없습니다.", e);
        }
    }

    public void confirm(Reservation reservation) {
        try {
            Long result = redisTemplate.execute(
                    CONFIRM_SCRIPT,
                    List.of(key(reservation.seatId())),
                    reservation.pendingValue(),
                    reservation.confirmedValue()
            );
            count(Long.valueOf(1L).equals(result) ? "confirmed" : "confirm_skipped");
        } catch (DataAccessException e) {
            count("confirm_failed");
            log.warn("Redis reservation confirmation failed for seatId={}; pending key will expire", reservation.seatId(), e);
        }
    }

    public void releasePending(Reservation reservation) {
        try {
            redisTemplate.execute(RELEASE_PENDING_SCRIPT, List.of(key(reservation.seatId())), reservation.pendingValue());
            count("released");
        } catch (DataAccessException e) {
            count("release_failed");
            log.warn("Redis pending reservation release failed for seatId={}", reservation.seatId(), e);
        }
    }

    public void releaseConfirmed(Long seatId) {
        try {
            redisTemplate.execute(RELEASE_CONFIRMED_SCRIPT, List.of(key(seatId)), CONFIRMED_PREFIX);
            count("cancelled");
        } catch (DataAccessException e) {
            count("cancel_release_failed");
            log.warn("Redis confirmed reservation release failed for seatId={}", seatId, e);
        }
    }

    private String key(Long seatId) {
        return KEY_PREFIX + seatId;
    }

    private String pendingValue(Long userId) {
        return PENDING_PREFIX + userId;
    }

    private String confirmedValue(Long userId) {
        return CONFIRMED_PREFIX + userId;
    }

    private void count(String outcome) {
        meterRegistry.counter("booking.reservation.requests", "outcome", outcome).increment();
    }

    public record Reservation(Long seatId, String pendingValue, String confirmedValue) {
    }
}
