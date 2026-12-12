package com.ticketing.backend.domain.real.bot;

import java.util.Arrays;
import java.util.SplittableRandom;

final class ClickRank {

    static final int N = 10_000;
    static final int W = 120;
    static final int TAU = 10;
    private static final double WINDOW_MASS = 1 - Math.exp(-(double) W / TAU);

    private ClickRank() {
    }

    static int fasterVirtual(double ms, int realCount) {
        int virtual = realCount < N ? N - realCount : 0;
        double seconds = ms / 1000;
        if (seconds > W) {
            return virtual;
        }

        return (int) Math.max(0, Math.ceil(virtual * fraction(seconds)) - 1);
    }

    static double fraction(double seconds) {
        return (1 - Math.exp(-seconds / TAU)) / WINDOW_MASS;
    }

    static long[] clickTimes(long seed, int count) {
        var random = new SplittableRandom(seed);
        long[] times = new long[count];
        for (int index = 0; index < times.length; index++) {
            times[index] = (long) (-TAU * Math.log1p(-random.nextDouble() * WINDOW_MASS) * 1000);
        }
        Arrays.sort(times);
        return times;
    }
}
