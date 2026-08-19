package com.ticketing.load;

import io.gatling.javaapi.core.ScenarioBuilder;
import io.gatling.javaapi.core.Simulation;
import io.gatling.javaapi.http.HttpProtocolBuilder;

import java.time.Duration;

import static io.gatling.javaapi.core.CoreDsl.atOnceUsers;
import static io.gatling.javaapi.core.CoreDsl.csv;
import static io.gatling.javaapi.core.CoreDsl.details;
import static io.gatling.javaapi.core.CoreDsl.global;
import static io.gatling.javaapi.core.CoreDsl.jsonPath;
import static io.gatling.javaapi.core.CoreDsl.scenario;
import static io.gatling.javaapi.core.CoreDsl.StringBody;
import static io.gatling.javaapi.http.HttpDsl.http;
import static io.gatling.javaapi.http.HttpDsl.sse;
import static io.gatling.javaapi.http.HttpDsl.status;

/**
 * 사전 발급한 서로 다른 JWT로 queue lifecycle의 SSE 경로만 부하 검증한다.
 *
 * <p>로그인 부하는 별도 k6 시나리오와 분리한다. 이 Simulation은 같은 순간에
 * queue enter와 SSE 연결이 몰릴 때, 각 세션이 READY 이벤트를 받고 정상적으로
 * exit 되는지를 검증하는 것이 목적이다.</p>
 */
public class QueueSseAdmissionSimulation extends Simulation {

    private static final String BASE_URL = requiredProperty("baseUrl");
    private static final long CONCERT_ID = longProperty("concertId", 1L);
    private static final int USERS = intProperty("users", 100);
    private static final int READY_TIMEOUT_SECONDS = intProperty("readyTimeoutSeconds", 180);
    private static final String TOKEN_FILE = requiredProperty("tokenFile");

    private final HttpProtocolBuilder httpProtocol = http
            .baseUrl(BASE_URL)
            .contentTypeHeader("application/json")
            // READY 이벤트가 check 등록 전에 도착하는 것을 막기 위해 연결 요청에 await를 붙인다.
            .sseUnmatchedInboundMessageBufferSize(8);

    private final ScenarioBuilder queueSseLifecycle = scenario("Queue SSE admission lifecycle")
            .feed(csv(TOKEN_FILE).queue())
            .exec(session -> session.set("clientId", "gatling-sse-" + session.userId()))
            .exec(
                    http("queue enter")
                            .post("/api/queue/enter")
                            .header("Authorization", "Bearer #{accessToken}")
                            .body(StringBody(session -> """
                                    {"concertId":%d,"clientId":"%s"}
                                    """.formatted(CONCERT_ID, session.getString("clientId"))))
                            .check(
                                    status().is(201),
                                    jsonPath("$.data.uuid").saveAs("queueUuid")
                            )
            )
            .exitHereIfFailed()
            .exec(
                    // EventSource와 동일하게 query token을 사용한다. 서버는 이 SSE 경로에만 허용한다.
                    sse("queue status SSE")
                            .get("/api/queue/status/#{queueUuid}?token=#{accessToken}")
                            .await(READY_TIMEOUT_SECONDS).on(
                                    sse.checkMessage("READY event")
                                            .matching(jsonPath("$.data.status").is("READY"))
                                            .check(jsonPath("$.data.uuid").isEL("#{queueUuid}"))
                            )
            )
            // SSE 연결이 실패해도 이미 만든 queue session은 반드시 exit으로 정리한다.
            // 실패 자체는 Gatling assertion이 계속 검출한다.
            .exec(sse("close queue SSE").close())
            .exec(
                    http("queue exit")
                            .post("/api/queue/exit")
                            .header("Authorization", "Bearer #{accessToken}")
                            .body(StringBody("{\"uuid\":\"#{queueUuid}\"}"))
                            .check(status().is(204))
            );

    {
        setUp(queueSseLifecycle.injectOpen(atOnceUsers(USERS)))
                .protocols(httpProtocol)
                .assertions(
                        global().failedRequests().percent().lt(1.0),
                        details("queue enter").failedRequests().count().is(0L),
                        details("queue status SSE").failedRequests().count().is(0L),
                        details("queue exit").failedRequests().count().is(0L)
                )
                .maxDuration(Duration.ofSeconds(READY_TIMEOUT_SECONDS + 60L));
    }

    private static String requiredProperty(String name) {
        String value = System.getProperty(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing required system property: -D" + name + "=<value>");
        }
        return value;
    }

    private static int intProperty(String name, int defaultValue) {
        return Integer.parseInt(System.getProperty(name, String.valueOf(defaultValue)));
    }

    private static long longProperty(String name, long defaultValue) {
        return Long.parseLong(System.getProperty(name, String.valueOf(defaultValue)));
    }
}
