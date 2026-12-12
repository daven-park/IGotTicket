package com.ticketing.backend.domain.pet.entity;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum PetItem {
    SNACK(Kind.FOOD, 10, 25),
    MEAL(Kind.FOOD, 25, 70),
    RIBBON(Kind.DECORATION, 30, 0);

    private final Kind kind;
    private final int price;
    private final int xp;

    public enum Kind {
        FOOD,
        DECORATION
    }
}
