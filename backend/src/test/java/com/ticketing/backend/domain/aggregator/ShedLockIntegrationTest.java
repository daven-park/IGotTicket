package com.ticketing.backend.domain.aggregator;

import com.ticketing.backend.support.IntegrationTestSupport;
import net.javacrumbs.shedlock.core.LockConfiguration;
import net.javacrumbs.shedlock.core.LockProvider;
import net.javacrumbs.shedlock.core.SimpleLock;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;

class ShedLockIntegrationTest extends IntegrationTestSupport {

    @Autowired LockProvider lockProvider;

    @Test
    @DisplayName("AGG-12 락을 쥔 동안 같은 이름의 두 번째 획득은 실패하고, 해제 뒤에는 다시 얻는다")
    void lock_heldLock_secondAcquireFails() {
        LockConfiguration config = new LockConfiguration(
                Instant.now(), "concert-aggregation-YES24", Duration.ofMinutes(1), Duration.ZERO);

        Optional<SimpleLock> first = lockProvider.lock(config);
        Optional<SimpleLock> second = lockProvider.lock(config);

        assertThat(first).isPresent();
        assertThat(second).isEmpty();

        first.get().unlock();
        Optional<SimpleLock> afterUnlock = lockProvider.lock(config);
        assertThat(afterUnlock).isPresent();
        afterUnlock.get().unlock();
    }
}
