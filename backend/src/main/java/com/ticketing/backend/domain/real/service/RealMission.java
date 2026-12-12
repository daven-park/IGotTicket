package com.ticketing.backend.domain.real.service;

import java.util.List;
import java.util.Random;

record RealMission(int round, String targetZone, String fallbackZone) {

    static final List<String> ZONES = List.of("VIP", "A", "B", "C", "D", "E", "F");

    static RealMission fromSeed(long seed) {
        var random = new Random(seed);
        int round = random.nextInt(3) + 1;
        int target = random.nextInt(ZONES.size());
        int fallback = random.nextInt(ZONES.size() - 1);
        if (fallback >= target) {
            fallback++;
        }
        return new RealMission(round, ZONES.get(target), ZONES.get(fallback));
    }
}
