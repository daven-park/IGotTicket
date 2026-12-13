package com.ticketing.backend.support;

import com.ticketing.backend.domain.real.service.RealRetentionJob;
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;

import static org.assertj.core.api.Assertions.assertThat;

class IntegrationDataSourceTest extends IntegrationTestSupport {

    @Autowired
    private HikariDataSource dataSource;

    @Autowired
    private ScheduledAnnotationBeanPostProcessor scheduledTasks;

    @Autowired
    private Environment environment;

    @Test
    @DisplayName("T10d caps the Hikari pool for shared PostgreSQL integration tests")
    void capsPoolForSharedPostgres() {
        assertThat(dataSource.getMaximumPoolSize()).isLessThanOrEqualTo(4);
        assertThat(dataSource.getMinimumIdle()).isLessThanOrEqualTo(1);
    }

    @Test
    @DisplayName("UIR-REAL-09 disables the retention cron in test contexts")
    void disablesRetentionCron() {
        assertThat(environment.getProperty("real.retention.cron")).isEqualTo("-");
        assertThat(scheduledTasks.getScheduledTasks()).noneMatch(task ->
                task.toString().equals(RealRetentionJob.class.getName() + ".run"));
    }
}
