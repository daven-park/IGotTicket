package com.ticketing.backend.domain.real.entity;

import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.Instant;
import java.time.temporal.ChronoUnit;

@Entity
@Table(name = "real_rooms")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Getter
public class RealRoom {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, updatable = false)
    private Long userId;

    @Column(nullable = false, updatable = false, unique = true)
    private Long concertId;

    @Column(nullable = false, updatable = false, length = 50)
    private String templateId;

    @Column(nullable = false, updatable = false)
    private int seatCount;

    @Column(nullable = false, updatable = false)
    private int botCount;

    @Column(nullable = false, updatable = false)
    private int waitMinutes;

    @Column(nullable = false, updatable = false)
    private long seed;

    @Column(nullable = false, updatable = false)
    private int targetRound;

    @Column(nullable = false, updatable = false, length = 10)
    private String targetZone;

    @Column(nullable = false, updatable = false, length = 10)
    private String fallbackZone;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Column(nullable = false, updatable = false)
    private Instant openAt;

    @Column(nullable = false, updatable = false)
    private Instant expiresAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private RealRoomStatus status;

    @Builder
    public RealRoom(Long userId, Long concertId, String templateId, int seatCount, int botCount,
                    int waitMinutes, long seed, int targetRound, String targetZone, String fallbackZone,
                    Instant createdAt) {
        this.userId = userId;
        this.concertId = concertId;
        this.templateId = templateId;
        this.seatCount = seatCount;
        this.botCount = botCount;
        this.waitMinutes = waitMinutes;
        this.seed = seed;
        this.targetRound = targetRound;
        this.targetZone = targetZone;
        this.fallbackZone = fallbackZone;
        this.createdAt = createdAt.truncatedTo(ChronoUnit.MICROS);
        this.openAt = this.createdAt.plus(waitMinutes, ChronoUnit.MINUTES);
        this.expiresAt = openAt.plus(30, ChronoUnit.MINUTES);
        this.status = RealRoomStatus.WAITING;
    }

    public RealRoomStatus statusAt(Instant now) {
        if (status == RealRoomStatus.CLOSED || !now.isBefore(expiresAt)) {
            return RealRoomStatus.CLOSED;
        }
        if (!now.isBefore(openAt)) {
            return RealRoomStatus.OPEN;
        }
        return status;
    }

    public void close() {
        status = RealRoomStatus.CLOSED;
    }
}
