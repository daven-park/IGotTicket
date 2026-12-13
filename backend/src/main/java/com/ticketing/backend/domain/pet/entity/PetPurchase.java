package com.ticketing.backend.domain.pet.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "pet_purchases")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class PetPurchase {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, updatable = false)
    private Long userId;

    @Column(nullable = false, updatable = false)
    private UUID requestId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, updatable = false, length = 20)
    private PetItem itemId;

    @Column(nullable = false, updatable = false)
    private int pointsSpent;

    @Column(nullable = false, updatable = false)
    private int xpGained;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Builder
    private PetPurchase(long userId, UUID requestId, PetItem item, Instant at) {
        this.userId = userId;
        this.requestId = requestId;
        this.itemId = item;
        this.pointsSpent = item.getPrice();
        this.xpGained = item.getXp();
        this.createdAt = at;
    }
}
