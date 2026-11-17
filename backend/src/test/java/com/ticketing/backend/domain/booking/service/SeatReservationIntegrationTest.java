package com.ticketing.backend.domain.booking.service;

import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;


import static org.assertj.core.api.Assertions.assertThat;

@org.springframework.boot.test.context.SpringBootTest(properties = "booking.reservation.ttl=90s")
class SeatReservationIntegrationTest extends IntegrationTestSupport {
    @Autowired SeatReservationService reservations;
    @Autowired StringRedisTemplate redis;

    @Test
    void acquireUsesExpiryAndOnlyOneOwnerCanReserveSeat() {
        var first = reservations.tryReserve(901L, 1L);
        assertThat(first).isNotNull();
        assertThat(redis.opsForValue().get(key(901L))).isEqualTo(first.pendingValue());
        assertThat(redis.getExpire(key(901L))).isBetween(1L, 90L);
        assertThat(reservations.tryReserve(901L, 2L)).isNull();
        assertThat(redis.opsForValue().get(key(901L))).isEqualTo(first.pendingValue());
    }

    @Test
    void pendingReleaseComparesExactRequestOwner() {
        var owner = reservations.tryReserve(902L, 1L);
        var impostor = new SeatReservationService.Reservation(902L, "PENDING:2:" + java.util.UUID.randomUUID(), "CONFIRMED:2");
        reservations.releasePending(impostor);
        assertThat(redis.opsForValue().get(key(902L))).isEqualTo(owner.pendingValue());
        reservations.releasePending(owner);
        assertThat(redis.hasKey(key(902L))).isFalse();
    }

    @Test
    void confirmationRemovesTtlAndCancellationDeletesOnlyConfirmedKeys() {
        var owner = reservations.tryReserve(903L, 1L);
        reservations.releaseConfirmed(903L);
        assertThat(redis.opsForValue().get(key(903L))).isEqualTo(owner.pendingValue());
        reservations.confirm(owner);
        assertThat(redis.opsForValue().get(key(903L))).isEqualTo(owner.confirmedValue());
        assertThat(redis.getExpire(key(903L))).isEqualTo(-1L);
        reservations.releasePending(owner);
        assertThat(redis.opsForValue().get(key(903L))).isEqualTo(owner.confirmedValue());
        reservations.releaseConfirmed(903L);
        assertThat(redis.hasKey(key(903L))).isFalse();
        reservations.releaseConfirmed(903L);
        assertThat(redis.hasKey(key(903L))).isFalse();
    }

    @Test
    void confirmationRecoversMissingKeyButNeverOverwritesNewOwner() {
        var owner = reservations.tryReserve(904L, 1L);
        redis.delete(key(904L));
        reservations.confirm(owner);
        assertThat(redis.opsForValue().get(key(904L))).isEqualTo(owner.confirmedValue());
        redis.delete(key(904L));
        var newer = reservations.tryReserve(904L, 2L);
        reservations.confirm(owner);
        assertThat(redis.opsForValue().get(key(904L))).isEqualTo(newer.pendingValue());
        assertThat(redis.getExpire(key(904L))).isPositive();
    }
    private String key(long seatId) {
        return "booking:seat-reservation:" + seatId;
    }
}
