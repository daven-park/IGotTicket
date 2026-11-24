package com.ticketing.backend.domain.aggregator.collector;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class RequestPacerTest {

    private static final Duration INTERVAL = Duration.ofSeconds(3);

    private final MutableClock clock = new MutableClock(Instant.parse("2026-11-24T00:00:00Z"));
    private final List<Duration> sleeps = new ArrayList<>();
    private final RequestPacer pacer = new RequestPacer(INTERVAL, clock, duration -> {
        sleeps.add(duration);
        clock.advance(duration);
    });

    @AfterEach
    void clearInterruptFlag() {
        Thread.interrupted();
    }

    @Test
    @DisplayName("AGG-07 첫 요청은 기다리지 않는다")
    void awaitTurn_firstCall_doesNotSleep() {
        pacer.awaitTurn();

        assertThat(sleeps).isEmpty();
    }

    @Test
    @DisplayName("AGG-07 간격 안의 다음 요청은 남은 시간만 기다린다")
    void awaitTurn_withinInterval_sleepsRemaining() {
        pacer.awaitTurn();
        clock.advance(Duration.ofSeconds(1));

        pacer.awaitTurn();

        assertThat(sleeps).containsExactly(Duration.ofSeconds(2));
    }

    @Test
    @DisplayName("AGG-07 간격이 지난 다음 요청은 기다리지 않는다")
    void awaitTurn_afterInterval_doesNotSleep() {
        pacer.awaitTurn();
        clock.advance(INTERVAL);

        pacer.awaitTurn();

        assertThat(sleeps).isEmpty();
    }

    @Test
    @DisplayName("AGG-07 대기 중 인터럽트되면 수집 예외로 바꾸고 인터럽트 상태를 유지한다")
    void awaitTurn_interrupted_throwsAndKeepsInterruptFlag() {
        RequestPacer interrupted = new RequestPacer(INTERVAL, clock, duration -> {
            throw new InterruptedException();
        });
        interrupted.awaitTurn();

        assertThatThrownBy(interrupted::awaitTurn).isInstanceOf(SourceCollectionException.class);
        assertThat(Thread.currentThread().isInterrupted()).isTrue();
    }

    static final class MutableClock extends Clock {
        private Instant now;

        MutableClock(Instant now) {
            this.now = now;
        }

        void advance(Duration duration) {
            now = now.plus(duration);
        }

        @Override
        public ZoneId getZone() {
            return ZoneOffset.UTC;
        }

        @Override
        public Clock withZone(ZoneId zone) {
            return this;
        }

        @Override
        public Instant instant() {
            return now;
        }
    }
}
