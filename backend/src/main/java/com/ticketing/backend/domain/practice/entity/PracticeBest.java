package com.ticketing.backend.domain.practice.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import lombok.AccessLevel;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.UpdateTimestamp;
import java.time.LocalDateTime;

@Entity
@Table(name = "practice_best", uniqueConstraints = @UniqueConstraint(name = "uk_practice_best_record",
        columnNames = {"user_id", "mode", "site_id", "venue_id"}))
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class PracticeBest {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(nullable = false)
    private Long userId;
    @Column(nullable = false, length = 20)
    private String mode;
    @Column(nullable = false, length = 20)
    private String siteId;
    @Column(length = 30)
    private String venueId;
    @Column(nullable = false)
    private int reachedRound;
    @Column(nullable = false)
    private long totalMs;
    @UpdateTimestamp
    @Column(nullable = false)
    private LocalDateTime updatedAt;

    @Builder
    public PracticeBest(Long userId, String mode, String siteId, String venueId, int reachedRound, long totalMs) {
        this.userId = userId;
        this.mode = mode;
        this.siteId = siteId;
        this.venueId = venueId;
        this.reachedRound = reachedRound;
        this.totalMs = totalMs;
    }

    public boolean improveIfBetter(int nextRound, long nextTotalMs) {
        boolean better = nextRound > reachedRound || (nextRound == reachedRound && nextTotalMs < totalMs);
        if (!better) return false;
        reachedRound = nextRound;
        totalMs = nextTotalMs;
        return true;
    }
}
