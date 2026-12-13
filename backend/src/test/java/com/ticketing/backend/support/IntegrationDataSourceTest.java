package com.ticketing.backend.support;

import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;

class IntegrationDataSourceTest extends IntegrationTestSupport {

    @Autowired
    private HikariDataSource dataSource;

    @Test
    @DisplayName("T10d caps the Hikari pool for shared PostgreSQL integration tests")
    void capsPoolForSharedPostgres() {
        assertThat(dataSource.getMaximumPoolSize()).isLessThanOrEqualTo(4);
        assertThat(dataSource.getMinimumIdle()).isLessThanOrEqualTo(1);
    }
}
