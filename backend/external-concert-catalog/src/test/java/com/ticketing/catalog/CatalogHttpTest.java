package com.ticketing.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.ApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;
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
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.boot.test.context.SpringBootTest.UseMainMethod.ALWAYS;
import static org.springframework.boot.test.context.SpringBootTest.WebEnvironment.RANDOM_PORT;

@SpringBootTest(classes = CatalogApplication.class, useMainMethod = ALWAYS, webEnvironment = RANDOM_PORT,
        properties = {
                "spring.datasource.url=jdbc:postgresql://127.0.0.1:1/ticketing",
                "spring.flyway.url=jdbc:postgresql://127.0.0.1:1/ticketing",
                "concert-aggregator.enabled=true",
                "cors.allowed-origins= https://browser.test, ,https://second.test",
                "management.endpoint.health.show-components=always"
        })
@Testcontainers
@Sql("/catalog-fixture.sql")
class CatalogHttpTest {
    private static final String CATALOG_PATH = "/api/external-concerts";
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

    @Autowired
    JdbcTemplate database;

    @Autowired
    ApplicationContext context;

    @Test
    @DisplayName("ROLL-05 public catalog preserves configured credentialed browser reads")
    void catalogBrowserOrigins() throws Exception {
        var uri = URI.create("http://localhost:" + port + CATALOG_PATH);
        for (String method : List.of("GET", "OPTIONS")) {
            var request = HttpRequest.newBuilder(uri).header("Origin", "https://browser.test")
                    .method(method, HttpRequest.BodyPublishers.noBody());
            if (method.equals("OPTIONS")) request.header("Access-Control-Request-Method", "GET");
            var reply = HTTP.send(request.build(), HttpResponse.BodyHandlers.discarding());
            assertThat(reply.statusCode()).isEqualTo(200);
            assertThat(reply.headers().firstValue("Access-Control-Allow-Origin")).contains("https://browser.test");
            assertThat(reply.headers().firstValue("Access-Control-Allow-Credentials")).contains("true");
        }
        var denied = HttpRequest.newBuilder(uri).header("Origin", "https://unlisted.test")
                .header("Access-Control-Request-Method", "GET").method("OPTIONS", HttpRequest.BodyPublishers.noBody());
        var reply = HTTP.send(denied.build(), HttpResponse.BodyHandlers.discarding());
        assertThat(reply.statusCode()).isEqualTo(403);
        assertThat(reply.headers().firstValue("Access-Control-Allow-Origin")).isEmpty();
    }

    @Test
    @DisplayName("CAT-01 public success envelope and start date/id order")
    void listsExternalConcerts() throws Exception {
        JsonNode response = getJson(CATALOG_PATH, 200);

        assertThat(response).isEqualTo(JSON.readTree("""
                {"success":true,"data":{"content":[
                  {"id":2,"source":"MELON_TICKET","externalId":"first","title":"Synthetic first show",
                   "venue":"Test hall","startDate":"2027-01-01","endDate":"2027-01-02",
                   "posterUrl":"https://example.test/poster.jpg","detailUrl":"https://example.test/first",
                   "lastSeenAt":"2026-12-01T12:30:45"},
                  {"id":3,"source":"YES24","externalId":"second","title":"Synthetic second show",
                   "venue":null,"startDate":"2027-01-01","endDate":"2027-01-01",
                   "posterUrl":null,"detailUrl":"https://example.test/second","lastSeenAt":"2026-12-01T12:30:45"},
                  {"id":1,"source":"YES24","externalId":"later","title":"Synthetic late show",
                   "venue":null,"startDate":"2027-02-01","endDate":"2027-02-01",
                   "posterUrl":null,"detailUrl":"https://example.test/later","lastSeenAt":"2026-12-01T12:30:45"}],
                  "totalElements":3,"totalPages":1,"page":0,"size":20,
                  "lastSeenBySource":{"NOL_TICKET":null,"INTERPARK":null,
                   "MELON_TICKET":"2026-12-01T12:30:45","YES24":"2026-12-01T12:30:45"}},"message":null}
                """));
    }

    @Test
    @DisplayName("CAT-01 filters normalized source, supports page boundaries and empty pages")
    void paginatesAndFilters() throws Exception {
        JsonNode data = getJson(CATALOG_PATH + "?source=%20yes24%20&page=1&size=1", 200).get("data");
        assertThat(data.get("content").size()).isEqualTo(1);
        assertThat(data.at("/content/0/externalId").asText()).isEqualTo("later");
        assertThat(data.get("totalElements").asInt()).isEqualTo(2);
        assertThat(data.get("totalPages").asInt()).isEqualTo(2);
        assertThat(data.get("page").asInt()).isEqualTo(1);
        assertThat(data.get("size").asInt()).isEqualTo(1);

        JsonNode blank = getJson(CATALOG_PATH + "?source=%20&size=50", 200).get("data");
        assertThat(blank.get("content").size()).isEqualTo(3);
        assertThat(blank.get("size").asInt()).isEqualTo(50);
        JsonNode empty = getJson(CATALOG_PATH + "?source=NOL_TICKET", 200).get("data");
        assertThat(empty.get("content")).isEqualTo(JSON.createArrayNode());
        assertThat(empty.get("totalElements").asInt()).isZero();
        JsonNode pastEnd = getJson(CATALOG_PATH + "?page=3&size=1", 200).get("data");
        assertThat(pastEnd.get("content")).isEqualTo(JSON.createArrayNode());
        assertThat(pastEnd.get("totalElements").asInt()).isEqualTo(3);
    }

    @ParameterizedTest
    @CsvSource({
            "page=3&size=1,3,1,3,3",
            "page=2147483647&size=1,2147483647,1,3,3",
            "page=1073741824&size=2&source=%20yes24%20,1073741824,2,2,1",
            "page=2147483647&size=50,2147483647,50,3,1"
    })
    @DisplayName("CAT-01 returns exact empty page metadata across the JPA offset boundary")
    void returnsEmptyPageMetadata(String query, int page, int size, int count, int pages) throws Exception {
        var expected = JSON.createObjectNode();
        expected.put("success", true).putNull("message");
        var data = expected.putObject("data").put("totalElements", count).put("totalPages", pages)
                .put("page", page).put("size", size);
        data.putArray("content");
        data.putObject("lastSeenBySource").putNull("NOL_TICKET").putNull("INTERPARK")
                .put("MELON_TICKET", "2026-12-01T12:30:45").put("YES24", "2026-12-01T12:30:45");
        assertThat(getJson(CATALOG_PATH + "?" + query, 200)).isEqualTo(expected);
    }

    @ParameterizedTest
    @CsvSource({
            "source=INTERNAL, 자체 공연은 /api/concerts에서 조회합니다.",
            "source=UNKNOWN_SITE, 지원하지 않는 출처입니다.",
            "page=-1, page는 0 이상이어야 합니다.",
            "size=0, size는 1 이상 50 이하여야 합니다.",
            "size=51, size는 1 이상 50 이하여야 합니다.",
            "page=abc, 요청 파라미터 형식이 올바르지 않습니다: page",
            "page=2147483648, 요청 파라미터 형식이 올바르지 않습니다: page",
            "size=abc, 요청 파라미터 형식이 올바르지 않습니다: size",
            "size=2147483648, 요청 파라미터 형식이 올바르지 않습니다: size"
    })
    @DisplayName("CAT-02 rejects invalid query values with the legacy 400 envelope")
    void rejectsInvalidParameters(String query, String message) throws Exception {
        assertThat(getJson(CATALOG_PATH + "?" + query, 400)).isEqualTo(
                JSON.createObjectNode().put("success", false).putNull("data").put("message", message));
    }

    @Test
    @DisplayName("CAT-03 CAT-04 starts with only the catalog schema, API and database health")
    void startsWithOnlyCatalogSchemaAndHealth() throws Exception {
        assertThat(database.queryForObject("SELECT current_database()", String.class))
                .isEqualTo("external_concert_catalog");
        assertThat(database.queryForList("""
                SELECT tablename FROM pg_tables WHERE schemaname = 'public'
                """, String.class)).containsExactlyInAnyOrder("external_concerts", "flyway_schema_history");
        assertThat(database.queryForList("""
                SELECT script FROM flyway_schema_history WHERE success
                """, String.class)).containsExactly("V1__create_external_concerts.sql");
        assertThat(context.getBeanNamesForType(ScheduledAnnotationBeanPostProcessor.class)).isEmpty();

        JsonNode health = getJson("/actuator/health", 200);
        assertThat(health.get("status").asText()).isEqualTo("UP");
        assertThat(health.at("/components/db/status").asText()).isEqualTo("UP");
        for (String path : List.of("/api/concerts", "/api/concerts/1/seats", "/api/bookings/me",
                "/api/queue/status/00000000-0000-0000-0000-000000000001/snapshot",
                "/api/practice/ranking", "/actuator/beans")) {
            assertThat(get(path).statusCode()).as(path).isEqualTo(404);
        }
        HttpResponse<Void> write = HTTP.send(request(CATALOG_PATH).POST(HttpRequest.BodyPublishers.noBody()).build(),
                HttpResponse.BodyHandlers.discarding());
        assertThat(write.statusCode()).isEqualTo(405);
    }

    private JsonNode getJson(String path, int expectedStatus) throws Exception {
        HttpResponse<String> response = get(path);
        assertThat(response.statusCode()).as(path).isEqualTo(expectedStatus);
        return JSON.readTree(response.body());
    }

    private HttpResponse<String> get(String path) throws Exception {
        return HTTP.send(request(path).GET().build(), HttpResponse.BodyHandlers.ofString());
    }

    private HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                .timeout(Duration.ofSeconds(5));
    }
}
