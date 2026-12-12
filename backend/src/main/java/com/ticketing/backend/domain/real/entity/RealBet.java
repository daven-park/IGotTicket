package com.ticketing.backend.domain.real.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "real_bets")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class RealBet {

    public static final int DAILY_CAP = 5;

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, updatable = false)
    private long userId;

    @Column(nullable = false, updatable = false)
    private long roomId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, updatable = false, length = 5)
    private Target target;

    @Column(nullable = false, updatable = false)
    private int stake;

    @Column(nullable = false, updatable = false, precision = 2, scale = 1)
    private BigDecimal multiplier;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 6)
    private Status status;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    private Instant settledAt;

    public RealBet(long userId, long roomId, Target target, int stake, Instant createdAt) {
        this.userId = userId;
        this.roomId = roomId;
        this.target = target;
        this.stake = stake;
        this.multiplier = target.multiplier;
        this.createdAt = createdAt;
        this.status = Status.PLACED;
    }

    public void settle(boolean won, Instant at) {
        status = won ? Status.WON : Status.LOST;
        settledAt = at;
    }

    public int payout() {
        return multiplier.multiply(BigDecimal.valueOf(stake)).intValue();
    }

    public enum Status { PLACED, WON, LOST }

    public enum Target {
        SEAT("1.5", 100),
        TOP30("2.0", 30),
        TOP10("3.0", 10);

        private final BigDecimal multiplier;
        private final int percentile;

        Target(String multiplier, int percentile) {
            this.multiplier = new BigDecimal(multiplier);
            this.percentile = percentile;
        }

        public boolean qualifies(int position, int competitors) {
            return this == SEAT || Math.ceilDiv(100L * position, competitors) <= percentile;
        }
    }
}
