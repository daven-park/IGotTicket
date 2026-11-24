package com.ticketing.backend.domain.practice.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.CreationTimestamp;
import java.time.LocalDateTime;

@Entity
@Table(name = "practice_result")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class PracticeResult {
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
    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @Builder
    public PracticeResult(Long userId, String mode, String siteId, String venueId, int reachedRound, long totalMs) {
        this.userId = userId;
        this.mode = mode;
        this.siteId = siteId;
        this.venueId = venueId;
        this.reachedRound = reachedRound;
        this.totalMs = totalMs;
    }
}
