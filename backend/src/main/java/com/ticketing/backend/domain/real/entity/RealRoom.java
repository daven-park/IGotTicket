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

    @Column(updatable = false)
    private Long userId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20, updatable = false)
    private RealRoomMode mode;

    @Column(updatable = false)
    private Instant slotStart;

    private Integer realCount;

    private Instant closedAt;

    @Column(updatable = false, unique = true)
    private Long concertId;

    @Column(insertable = false, updatable = false)
    private boolean archivedSoldOut;

    @Column(nullable = false, updatable = false, length = 50)
    private String templateId;

    @Column(nullable = false, updatable = false)
    private int seatCount;

    @Column(nullable = false)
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
                    Instant createdAt, Instant slotStart) {
        this.userId = userId;
        this.slotStart = slotStart;
        this.mode = slotStart == null ? RealRoomMode.PERSONAL : RealRoomMode.PUBLIC;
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
        this.openAt = (slotStart == null ? this.createdAt : slotStart).plus(waitMinutes, ChronoUnit.MINUTES);
        this.expiresAt = openAt.plus(30, ChronoUnit.MINUTES);
        this.status = RealRoomStatus.WAITING;
    }

    public RealRoomStatus statusAt(Instant now) {
        if (status == RealRoomStatus.CLOSED || !now.isBefore(expiresAt)) {
            return RealRoomStatus.CLOSED;
        }
        if (!isPublic() && !now.isBefore(openAt)) {
            return RealRoomStatus.OPEN;
        }
        return status;
    }

    public boolean isPublic() {
        return mode == RealRoomMode.PUBLIC;
    }

    public void openPublicRound(int joined, int botCount) {
        realCount = joined;
        this.botCount = botCount;
        status = RealRoomStatus.OPEN;
    }

    public void close(Instant now) {
        status = RealRoomStatus.CLOSED;
        closedAt = now;
    }
}
