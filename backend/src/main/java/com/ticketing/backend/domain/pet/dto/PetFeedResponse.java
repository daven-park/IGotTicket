package com.ticketing.backend.domain.pet.dto;

import com.ticketing.backend.domain.pet.entity.PetItem;
import com.ticketing.backend.domain.pet.entity.PetPurchase;

public record PetFeedResponse(PetState state, Purchase purchase) {

    public static PetFeedResponse from(PetState state, PetPurchase purchase) {
        return new PetFeedResponse(state, new Purchase(purchase.getItemId(), purchase.getPointsSpent(),
                purchase.getXpGained()));
    }

    public record Purchase(PetItem itemId, int pointsSpent, int xpGained) {}
}
