package com.ticketing.backend.domain.pet.dto;

import com.ticketing.backend.domain.pet.entity.Pet;
import com.ticketing.backend.domain.pet.entity.PetItem;
import com.ticketing.backend.domain.pet.entity.PetSpecies;

import java.util.List;
import java.util.stream.Stream;

public record PetState(Companion pet, long balance, Idle idle, List<PetSpecies> species, List<ShopItem> shop) {

    private static final List<PetSpecies> SPECIES = List.of(PetSpecies.values());
    private static final List<ShopItem> SHOP = Stream.of(PetItem.values())
            .map(item -> new ShopItem(item, item.getKind(), item.getPrice(), item.getXp()))
            .toList();

    public static PetState from(Pet pet, long balance, long idlePoints, int dailyCap) {
        return new PetState(pet == null ? null : Companion.from(pet), balance, new Idle(idlePoints, dailyCap),
                SPECIES, SHOP);
    }

    public record Companion(PetSpecies species, int level, long xp, long xpToNextLevel, PetItem decorationId) {
        static Companion from(Pet pet) {
            return new Companion(pet.getSpecies(), pet.getLevel(), pet.getXp(), pet.xpToNextLevel(), pet.getDecorationId());
        }
    }

    public record Idle(long pointsEarnedToday, int dailyPointCap) {}

    public record ShopItem(PetItem itemId, PetItem.Kind kind, int price, int xp) {}
}
