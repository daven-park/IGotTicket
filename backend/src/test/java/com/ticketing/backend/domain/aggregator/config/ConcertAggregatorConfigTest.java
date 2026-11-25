package com.ticketing.backend.domain.aggregator.config;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import com.ticketing.backend.domain.aggregator.collector.MelonTicketCollector;
import com.ticketing.backend.domain.aggregator.collector.PageFetcher;
import com.ticketing.backend.domain.aggregator.collector.SourceCollectionException;
import com.ticketing.backend.domain.aggregator.collector.Yes24TicketCollector;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** Verifies that configured values actually reach the wired collectors and fetcher (AGG-07, AGG-08). */
class ConcertAggregatorConfigTest {

    private static final String HOST = "127.0.0.1";
    private static final Clock FIXED_CLOCK = Clock.fixed(Instant.parse("2026-11-24T03:00:00Z"), ZoneOffset.UTC);
    private static final String MELON_EMPTY = "{\"result\":0,\"data\":[]}";
    private static final String YES24_EMPTY = "<input type='hidden' id='ListTotalCnt' value='0' />";

    private final ConcertAggregatorConfig config = new ConcertAggregatorConfig();
    private final AtomicReference<String> receivedUserAgent = new AtomicReference<>();
    private HttpServer server;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress(InetAddress.getByName(HOST), 0), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/ok", exchange -> {
            receivedUserAgent.set(exchange.getRequestHeaders().getFirst("User-Agent"));
            respond(exchange, "ok");
        });
        server.createContext("/slow", exchange -> {
            sleepQuietly(1_500);
            respond(exchange, "late");
        });
        server.start();
    }

    @AfterEach
    void stopServer() {
        server.stop(0);
    }

    @Test
    @DisplayName("AGG-08 설정한 User-Agent와 timeout이 실제 fetcher bean에 전달된다")
    void pageFetcher_usesConfiguredUserAgentAndTimeout() {
        PageFetcher fetcher = config.concertPageFetcher(properties("Configured-Agent/9", Duration.ofMillis(300),
                Duration.ofSeconds(1)));

        assertThat(fetcher.fetch(url("/ok"))).isEqualTo("ok");
        assertThat(receivedUserAgent.get()).isEqualTo("Configured-Agent/9");
        assertThatThrownBy(() -> fetcher.fetch(url("/slow"))).isInstanceOf(SourceCollectionException.class);
    }

    @Test
    @DisplayName("AGG-07 수집기마다 별도 pacer를 받고, 같은 수집기의 연속 요청에는 설정한 간격이 적용된다")
    void collectors_haveSeparatePacersWithConfiguredInterval() {
        ConcertAggregatorProperties properties = properties("agent", Duration.ofSeconds(2), Duration.ofSeconds(1));
        PageFetcher fakeSite = requestedUrl -> requestedUrl.contains("melon") ? MELON_EMPTY : YES24_EMPTY;
        MelonTicketCollector melon = config.melonTicketCollector(fakeSite, properties, FIXED_CLOCK);
        Yes24TicketCollector yes24 = config.yes24TicketCollector(fakeSite, properties, FIXED_CLOCK);

        melon.collect(1);
        long otherSourceMillis = elapsedMillis(() -> yes24.collect(1));
        long sameSourceMillis = elapsedMillis(() -> melon.collect(1));

        // A shared pacer would make the YES24 request wait the full 1s interval after the Melon request.
        assertThat(otherSourceMillis).isLessThan(500);
        assertThat(sameSourceMillis).isGreaterThanOrEqualTo(900);
    }

    private static ConcertAggregatorProperties properties(String userAgent, Duration timeout, Duration interval) {
        return new ConcertAggregatorProperties(true, userAgent, timeout, interval, Duration.ofMinutes(10), Map.of());
    }

    private static long elapsedMillis(Runnable action) {
        long start = System.nanoTime();
        action.run();
        return Duration.ofNanos(System.nanoTime() - start).toMillis();
    }

    private String url(String path) {
        return "http://" + HOST + ":" + server.getAddress().getPort() + path;
    }

    private static void sleepQuietly(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private static void respond(HttpExchange exchange, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }
}
