package com.ticketing.backend.domain.real.service;

import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

import java.time.Clock;

import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;
import static org.mockito.Mockito.mock;

class RealRetentionJobConfigurationTest {

    @ParameterizedTest(name = "days={0}, batch={1}")
    @CsvSource({"0, 50", "7, 0"})
    @DisplayName("UIR-REAL-09 rejects retention settings with zero days or zero batch size")
    void rejectsZeroDaysOrBatchSize(int days, int batch) {
        var locks = mock(LockingTaskExecutor.class);
        var transactions = mock(PlatformTransactionManager.class);
        var db = mock(NamedParameterJdbcTemplate.class);
        var queues = mock(RealRetentionQueueCleanup.class);

        assertThatIllegalArgumentException()
                .isThrownBy(() -> new RealRetentionJob(locks, transactions, db, queues, Clock.systemUTC(), days, batch))
                .withMessage("Real retention days and batch must be positive");
    }
}
