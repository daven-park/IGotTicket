package com.ticketing.backend.domain.aggregator;

import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.scheduler.ConcertAggregationScheduler;
import com.ticketing.backend.domain.aggregator.service.ConcertAggregationService;
import com.ticketing.backend.support.IntegrationTestSupport;
import net.javacrumbs.shedlock.core.LockConfiguration;
import net.javacrumbs.shedlock.core.LockProvider;
import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import net.javacrumbs.shedlock.core.SimpleLock;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

class ShedLockIntegrationTest extends IntegrationTestSupport {

    @Autowired LockProvider lockProvider;
    @Autowired LockingTaskExecutor lockingTaskExecutor;

    @Test
    @DisplayName("AGG-12 락을 쥔 동안 같은 이름의 두 번째 획득은 실패하고, 해제 뒤에는 다시 얻는다")
    void lock_heldLock_secondAcquireFails() {
        // Distinct from the scheduler test's lock name: lock rows persist across tests.
        LockConfiguration config = lockFor("agg-test-raw-provider-lock");

        Optional<SimpleLock> first = lockProvider.lock(config);
        Optional<SimpleLock> second = lockProvider.lock(config);

        assertThat(first).isPresent();
        assertThat(second).isEmpty();

        first.get().unlock();
        Optional<SimpleLock> afterUnlock = lockProvider.lock(config);
        assertThat(afterUnlock).isPresent();
        afterUnlock.get().unlock();
    }

    @Test
    @DisplayName("AGG-12 다른 곳이 출처 락을 쥔 동안 스케줄러는 수집하지 않고, 해제 뒤에는 수집한다")
    void scheduler_heldSourceLock_skipsCollectionUntilReleased() {
        ConcertAggregationService service = mock(ConcertAggregationService.class);
        ConcertAggregationScheduler scheduler = new ConcertAggregationScheduler(service, lockingTaskExecutor,
                new ConcertAggregatorProperties(true, "agent", Duration.ofSeconds(1), Duration.ofSeconds(1),
                        Duration.ofMinutes(10), Map.of()),
                Clock.systemUTC());
        SimpleLock heldByOtherPod = lockProvider.lock(lockFor("concert-aggregation-YES24")).orElseThrow();

        scheduler.collect(ConcertSource.YES24);
        verify(service, never()).run(ConcertSource.YES24);

        heldByOtherPod.unlock();
        scheduler.collect(ConcertSource.YES24);
        verify(service).run(ConcertSource.YES24);
    }

    private static LockConfiguration lockFor(String name) {
        return new LockConfiguration(Instant.now(), name, Duration.ofMinutes(1), Duration.ZERO);
    }
}
