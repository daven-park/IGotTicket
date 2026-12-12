package com.ticketing.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.jdbc.Sql;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;
import static org.springframework.boot.test.context.SpringBootTest.WebEnvironment.RANDOM_PORT;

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

    @Nested
    @DisplayName("UIR-HOME-06 start date bounds")
    @SpringBootTest(classes = CatalogApplication.class, webEnvironment = RANDOM_PORT)
    @Testcontainers
    @Sql("/catalog-fixture.sql")
    class StartDateBounds {
        private static final ObjectMapper JSON = new ObjectMapper();
        private static final HttpClient HTTP = HttpClient.newHttpClient();

        @Container
        static final PostgreSQLContainer POSTGRES = new PostgreSQLContainer("postgres:16")
                .withDatabaseName("external_concert_catalog")
                .withPassword(UUID.randomUUID().toString());

        @DynamicPropertySource
        static void database(DynamicPropertyRegistry registry) {
            registry.add("catalog.db.host", POSTGRES::getHost);
            registry.add("catalog.db.port", POSTGRES::getFirstMappedPort);
            registry.add("catalog.db.username", POSTGRES::getUsername);
            registry.add("catalog.db.password", POSTGRES::getPassword);
        }

        @LocalServerPort
        int port;

        @Test
        @DisplayName("UIR-HOME-06 filters by start date bounds and rejects bad ranges in the catalog candidate")
        void filtersByStartDateBoundsAndRejectsBadRanges() throws Exception {
            assertConcerts("startFrom=2027-01-01&startTo=2027-01-01", "first", "second");
            assertConcerts("startFrom=2027-02-01", "later");
            assertConcerts("startTo=2027-01-01", "first", "second");

            assertBadRange("startFrom=2027-1-01", "요청 파라미터 형식이 올바르지 않습니다: startFrom");
            assertBadRange("startTo=2027-02-30", "요청 파라미터 형식이 올바르지 않습니다: startTo");
            assertBadRange("startFrom=2027-02-01&startTo=2027-01-01", "startFrom은 startTo 이하여야 합니다.");
        }

        private void assertConcerts(String query, String... externalIds) throws Exception {
            JsonNode data = getJson(query, 200).get("data");
            assertThat(data.get("content")).as(query)
                    .extracting(row -> row.get("externalId").asText()).containsExactly(externalIds);
            assertThat(data.get("totalElements").asInt()).as(query).isEqualTo(externalIds.length);
        }

        private void assertBadRange(String query, String message) throws Exception {
            assertThat(getJson(query, 400)).isEqualTo(
                    JSON.createObjectNode().put("success", false).putNull("data").put("message", message));
        }

        private JsonNode getJson(String query, int expectedStatus) throws Exception {
            var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/external-concerts?" + query))
                    .timeout(Duration.ofSeconds(5)).GET().build();
            var response = HTTP.send(request, HttpResponse.BodyHandlers.ofString());
            assertThat(response.statusCode()).as(query).isEqualTo(expectedStatus);
            return JSON.readTree(response.body());
        }
    }
}
