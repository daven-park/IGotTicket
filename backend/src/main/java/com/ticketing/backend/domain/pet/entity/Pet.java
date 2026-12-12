package com.ticketing.backend.domain.pet.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Entity
@Table(name = "pets")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Pet {

    @Id
    private Long userId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, updatable = false, length = 20)
    private PetSpecies species;

    @Column(nullable = false)
    private int level;

    @Column(nullable = false)
    private long xp;

    @Enumerated(EnumType.STRING)
    @Column(length = 20)
    private PetItem decorationId;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant lastSeenAt;

    @Builder
    private Pet(long userId, PetSpecies species, Instant at) {
        this.userId = userId;
        this.species = species;
        this.level = 1;
        this.createdAt = at;
        this.lastSeenAt = at;
    }

    public long xpToNextLevel() {
        return 100L * level;
    }

    public void gainXp(int gained) {
        xp += gained;
        while (xp >= xpToNextLevel()) {
            xp -= xpToNextLevel();
            level++;
        }
    }

    public void equip(PetItem decoration) {
        decorationId = decoration;
    }

    public void recordPresence(Instant at) {
        if (at.isAfter(lastSeenAt)) {
            lastSeenAt = at;
        }
    }
}
