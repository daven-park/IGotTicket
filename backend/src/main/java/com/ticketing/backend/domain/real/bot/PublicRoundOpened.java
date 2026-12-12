package com.ticketing.backend.domain.real.bot;

import java.time.Instant;

public record PublicRoundOpened(long id, long concertId, int seatCount, int botCount, long seed, Instant openAt) {
}
