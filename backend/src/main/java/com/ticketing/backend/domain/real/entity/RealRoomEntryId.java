package com.ticketing.backend.domain.real.entity;

import jakarta.persistence.Embeddable;

@Embeddable
public record RealRoomEntryId(Long roomId, Long userId) {}
