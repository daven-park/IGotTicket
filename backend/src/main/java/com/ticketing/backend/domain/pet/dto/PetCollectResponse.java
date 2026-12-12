package com.ticketing.backend.domain.pet.dto;

public record PetCollectResponse(PetState state, Reward reward) {

    public record Reward(int hours, int pointsGranted, int xpGained) {}
}
