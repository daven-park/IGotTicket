package com.ticketing.catalog;

import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.util.UUID;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

class CatalogEndpointTest {
    @ParameterizedTest
    @ValueSource(strings = {"localhost", "catalog-db", "db2.zone-a.internal", "0.9.10.99", "100.199.249.255"})
    @DisplayName("CAT-03 preserves the single host, separate port, catalog database and credentials")
    void acceptsSingleHost(String host) {
        String password = UUID.randomUUID().toString();
        try (HikariDataSource dataSource = new CatalogApplication().catalogDataSource(host, 5433, "catalog", password)) {
            assertThat(dataSource.getJdbcUrl().equals("jdbc:postgresql://" + host + ":5433/external_concert_catalog"))
                    .as("fixed endpoint and database").isTrue();
            assertThat(dataSource.getUsername()).isEqualTo("catalog");
            assertThat(password.equals(dataSource.getPassword())).as("password preserved").isTrue();
        }
    }

    static Stream<String> invalidHosts() {
        return Stream.of("", " ", " db", "db ", "a..b", ".db", "db.", "-db", "db-", "a_b",
                "db/", "db?", "db#", "db@", "db%20", "db:5432", "a,b", "[::1]", "::1",
                "256.1.2.3", "01.2.3.4", "1.2.3", "123", "a".repeat(64), ("abc.".repeat(63) + "db"));
    }

    @ParameterizedTest
    @MethodSource("invalidHosts")
    @DisplayName("CAT-03 rejects invalid host before returning a datasource")
    void rejectsInvalidHost(String host) {
        assertThatIllegalArgumentException()
                .isThrownBy(() -> new CatalogApplication().catalogDataSource(host, 5432, "catalog", UUID.randomUUID().toString()))
                .withMessage("Invalid catalog database host");
    }
}
