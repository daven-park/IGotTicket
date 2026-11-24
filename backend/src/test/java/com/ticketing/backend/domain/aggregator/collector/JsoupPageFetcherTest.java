package com.ticketing.backend.domain.aggregator.collector;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** In-process IPv4 loopback server: no external network and no remote resources. */
class JsoupPageFetcherTest {

    private static final String USER_AGENT = "VirtualRoomConcertAggregator/test";

    private static final String HOST = "127.0.0.1";

    private HttpServer server;
    private final AtomicReference<String> receivedUserAgent = new AtomicReference<>();

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress(InetAddress.getByName(HOST), 0), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/ok", exchange -> {
            receivedUserAgent.set(exchange.getRequestHeaders().getFirst("User-Agent"));
            respond(exchange, 200, "{\"result\":0}");
        });
        server.createContext("/error", exchange -> respond(exchange, 503, "secret-error-body"));
        server.createContext("/slow", exchange -> {
            sleepQuietly(1_000);
            respond(exchange, 200, "late");
        });
        server.createContext("/stalled-body", exchange -> {
            exchange.getResponseHeaders().add("Content-Type", "application/json; charset=utf-8");
            exchange.sendResponseHeaders(200, 0);
            OutputStream out = exchange.getResponseBody();
            out.write("{\"result\":".getBytes(StandardCharsets.UTF_8));
            out.flush();
            sleepQuietly(1_000);
            out.write("0}".getBytes(StandardCharsets.UTF_8));
            out.close();
        });
        server.start();
    }

    @AfterEach
    void stopServer() {
        server.stop(0);
    }

    @Test
    @DisplayName("AGG-08 2xx 응답 본문을 반환하고 설정한 User-Agent를 보낸다")
    void fetch_success_returnsBodyWithUserAgent() {
        JsoupPageFetcher fetcher = new JsoupPageFetcher(USER_AGENT, Duration.ofSeconds(2));

        String body = fetcher.fetch(url("/ok"));

        assertThat(body).isEqualTo("{\"result\":0}");
        assertThat(receivedUserAgent.get()).isEqualTo(USER_AGENT);
    }

    @Test
    @DisplayName("AGG-08 2xx가 아니면 수집 예외이며 본문을 메시지에 넣지 않는다")
    void fetch_non2xx_throwsWithoutBody() {
        JsoupPageFetcher fetcher = new JsoupPageFetcher(USER_AGENT, Duration.ofSeconds(2));

        assertThatThrownBy(() -> fetcher.fetch(url("/error")))
                .isInstanceOf(SourceCollectionException.class)
                .hasMessageContaining("503")
                .message().doesNotContain("secret-error-body");
    }

    @Test
    @DisplayName("AGG-08 응답이 timeout보다 늦으면 수집 예외")
    void fetch_timeout_throwsException() {
        JsoupPageFetcher fetcher = new JsoupPageFetcher(USER_AGENT, Duration.ofMillis(200));

        assertThatThrownBy(() -> fetcher.fetch(url("/slow")))
                .isInstanceOf(SourceCollectionException.class)
                .hasCauseInstanceOf(IOException.class);
    }

    @Test
    @DisplayName("AGG-08 헤더는 왔지만 본문 읽기가 timeout을 넘기면 수집 예외")
    void fetch_stalledBodyAfterHeaders_throwsException() {
        JsoupPageFetcher fetcher = new JsoupPageFetcher(USER_AGENT, Duration.ofMillis(200));

        assertThatThrownBy(() -> fetcher.fetch(url("/stalled-body")))
                .isInstanceOf(SourceCollectionException.class)
                .hasCauseInstanceOf(IOException.class);
    }

    @Test
    @DisplayName("AGG-08 연결할 수 없으면 수집 예외")
    void fetch_connectionRefused_throwsException() throws IOException {
        int closedPort;
        try (ServerSocket socket = new ServerSocket(0, 0, InetAddress.getByName(HOST))) {
            closedPort = socket.getLocalPort();
        }
        JsoupPageFetcher fetcher = new JsoupPageFetcher(USER_AGENT, Duration.ofSeconds(1));

        assertThatThrownBy(() -> fetcher.fetch("http://" + HOST + ":" + closedPort + "/ok"))
                .isInstanceOf(SourceCollectionException.class)
                .hasCauseInstanceOf(IOException.class);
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

    private static void respond(com.sun.net.httpserver.HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }
}
