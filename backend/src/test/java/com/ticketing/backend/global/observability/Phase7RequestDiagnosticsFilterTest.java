package com.ticketing.backend.global.observability;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.nio.charset.StandardCharsets;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class Phase7RequestDiagnosticsFilterTest {
    private static final String NONCE = "1234567890abcdef1234567890abcdef";
    private final Phase7RequestDiagnosticsFilter filter = new Phase7RequestDiagnosticsFilter();
    private final Logger logger = (Logger) LoggerFactory.getLogger(Phase7RequestDiagnostics.class);
    private ListAppender<ILoggingEvent> captured;

    @BeforeEach
    void capture() {
        captured = new ListAppender<>();
        captured.start();
        logger.addAppender(captured);
    }

    @AfterEach
    void detach() {
        logger.detachAppender(captured);
        captured.stop();
        Phase7RequestDiagnostics.clear();
    }

    @Test
    void featureIsOffByDefaultAndExplicitlyEnabled() {
        ApplicationContextRunner context = new ApplicationContextRunner()
                .withUserConfiguration(Phase7RequestDiagnosticsFilter.class);
        context.run(c -> assertThat(c).doesNotHaveBean(Phase7RequestDiagnosticsFilter.class));
        context.withPropertyValues("phase7.request-diagnostics.enabled=true")
                .run(c -> assertThat(c).hasSingleBean(Phase7RequestDiagnosticsFilter.class));
    }

    @Test
    void correlatesFixedEventsAndStatusWithoutCredentialsOrBody() throws Exception {
        MockHttpServletRequest request = markedRequest();
        request.addHeader("Authorization", "Bearer synthetic-private-credential");
        request.addParameter("unrelated", "synthetic-private-query");
        request.setContent("synthetic-private-body".getBytes(StandardCharsets.UTF_8));
        MockHttpServletResponse response = new MockHttpServletResponse();
        filter.doFilter(request, response, (req, res) -> {
            Phase7RequestDiagnostics.record(Phase7RequestDiagnostics.Event.SESSION_UNAVAILABLE, 1);
            Phase7RequestDiagnostics.record(Phase7RequestDiagnostics.Event.CREATED, 2);
            response.setStatus(201);
        });
        assertThat(messages()).hasSize(4);
        assertThat(messages().getFirst()).matches("phase7_request event=BEGIN request_id=" + NONCE + " epoch_ms=[0-9]+");
        assertThat(messages().get(1)).endsWith("attempt=1");
        assertThat(messages().getLast()).matches("phase7_request event=END request_id=" + NONCE + " status=201 elapsed_us=[0-9]+ completion=RETURNED");
        assertThat(String.join("\n", messages())).doesNotContain("synthetic-private", "Authorization", "Bearer");
        Phase7RequestDiagnostics.record(Phase7RequestDiagnostics.Event.CREATED, 1);
        assertThat(messages()).hasSize(4);
    }

    @Test
    void ignoresInvalidDuplicateMismatchedAndZeroIdentifiers() throws Exception {
        for (String value : List.of("not-a-nonce", "0".repeat(32), NONCE + "\nprivate", "A".repeat(32))) {
            MockHttpServletRequest request = markedRequest();
            request.setParameter("phase7Request", value);
            invokeIgnored(request);
        }
        MockHttpServletRequest duplicate = markedRequest();
        duplicate.setParameter("phase7Request", NONCE, NONCE);
        invokeIgnored(duplicate);
        MockHttpServletRequest duplicateHeader = markedRequest();
        duplicateHeader.addHeader("traceparent", "00-" + NONCE + "-123456789abcdef0-01");
        invokeIgnored(duplicateHeader);
        for (String parent : List.of("00-" + "a".repeat(32) + "-123456789abcdef0-01",
                "00-" + NONCE + "-" + "0".repeat(16) + "-01",
                "00-" + NONCE + "-123456789abcdef0-02",
                "00-" + NONCE + "-123456789abcdef0-ff",
                "01-" + NONCE + "-123456789abcdef0-00")) {
            MockHttpServletRequest request = markedRequest();
            request.removeHeader("traceparent");
            request.addHeader("traceparent", parent);
            invokeIgnored(request);
        }
        assertThat(messages()).isEmpty();
    }

    @Test
    void unsampledRequestKeepsFailureCorrelationAndClearsContext() throws Exception {
        // given: sampling controls span export, while every valid nonce keeps fixed events.
        MockHttpServletRequest request = markedRequest();
        request.removeHeader("traceparent");
        request.addHeader("traceparent", "00-" + NONCE + "-123456789abcdef0-00");
        MockHttpServletResponse response = new MockHttpServletResponse();

        // when
        filter.doFilter(request, response, (req, res) -> {
            Phase7RequestDiagnostics.failure(Phase7RequestDiagnostics.Source.JWT_REVOCATION,
                    new org.springframework.dao.QueryTimeoutException("private-key",
                            new io.lettuce.core.RedisCommandTimeoutException("private-command")));
            response.setStatus(503);
        });

        // then
        assertThat(messages()).hasSize(3);
        assertThat(messages().getFirst()).contains("event=BEGIN request_id=" + NONCE);
        assertThat(messages().get(1)).endsWith("source=JWT_REVOCATION code=REDIS_TIMEOUT status=503");
        assertThat(messages().getLast()).contains("event=END request_id=" + NONCE + " status=503");
        assertThat(String.join("\n", messages())).doesNotContain("private-key", "private-command");
        Phase7RequestDiagnostics.failure(Phase7RequestDiagnostics.Source.CONTROLLER,
                new IllegalStateException("private"));
        assertThat(messages()).hasSize(3);
    }

    @Test
    void ignoresUnmarkedRequestsAndSseRoutes() throws Exception {
        invokeIgnored(new MockHttpServletRequest("POST", "/api/queue/enter"));
        MockHttpServletRequest sse = markedRequest();
        sse.setMethod("GET");
        sse.setRequestURI("/api/queue/status/private-session");
        sse.addParameter("token", "private-query-token");
        invokeIgnored(sse);
        assertThat(messages()).isEmpty();
    }

    @Test
    void recordsSecurityRejectionAndPropagatedFailureWithoutLeakingThreadContext() throws Exception {
        MockHttpServletResponse rejected = new MockHttpServletResponse();
        filter.doFilter(markedRequest(), rejected, (req, res) -> rejected.setStatus(401));
        assertThat(messages().getLast()).contains("status=401");
        captured.list.clear();
        RuntimeException failure = new IllegalStateException("private exception contents");
        assertThatThrownBy(() -> filter.doFilter(markedRequest(), new MockHttpServletResponse(),
                (req, res) -> { throw failure; })).isSameAs(failure);
        assertThat(messages().getLast()).contains("status=0").contains("completion=THREW");
        assertThat(String.join("\n", messages())).doesNotContain("private exception");
        invokeIgnored(new MockHttpServletRequest("POST", "/api/queue/enter"));
        assertThat(messages()).hasSize(2);
    }

    @Test
    void fixedFailureCodesDoNotParseMessagesAndDefendCauseCycles() {
        var source = Phase7RequestDiagnostics.Source.CONTROLLER;
        assertThat(Phase7RequestDiagnostics.classify(source,
                new org.springframework.dao.QueryTimeoutException("Redis command timed out private-key")))
                .isEqualTo(Phase7RequestDiagnostics.Code.DATASTORE_TIMEOUT);
        assertThat(Phase7RequestDiagnostics.classify(source,
                new org.springframework.dao.QueryTimeoutException("private", new io.lettuce.core.RedisCommandTimeoutException("private"))))
                .isEqualTo(Phase7RequestDiagnostics.Code.REDIS_TIMEOUT);
        assertThat(Phase7RequestDiagnostics.classify(source,
                new org.springframework.dao.QueryTimeoutException("private", new java.sql.SQLTimeoutException("private SQL"))))
                .isEqualTo(Phase7RequestDiagnostics.Code.DB_TIMEOUT);
        assertThat(Phase7RequestDiagnostics.classify(source, new IllegalStateException("private")))
                .isEqualTo(Phase7RequestDiagnostics.Code.UNKNOWN);
        RuntimeException a = new RuntimeException("private"), b = new RuntimeException("private", a);
        a.initCause(b);
        assertThat(Phase7RequestDiagnostics.classify(source, a)).isEqualTo(Phase7RequestDiagnostics.Code.UNKNOWN);
        Throwable deep = new java.sql.SQLTimeoutException("private");
        for (int i = 0; i < 40; i++) deep = new RuntimeException("private", deep);
        assertThat(Phase7RequestDiagnostics.classify(source, deep)).isEqualTo(Phase7RequestDiagnostics.Code.UNKNOWN);
    }

    @Test
    void controller503EmitsOrderedFixedFailureAndClearsContext() throws Exception {
        MockHttpServletResponse response = new MockHttpServletResponse();
        filter.doFilter(markedRequest(), response, (req, res) -> {
            var result = new com.ticketing.backend.global.exception.GlobalExceptionHandler().handleQueryTimeout(
                    new org.springframework.dao.QueryTimeoutException("private-token-key-SQL"));
            response.setStatus(result.getStatusCode().value());
            assertThat(result.getHeaders().getFirst("Retry-After")).isEqualTo("1");
        });
        assertThat(messages()).hasSize(3);
        assertThat(messages().get(1)).isEqualTo("phase7_request event=FAILURE request_id=" + NONCE
                + " source=CONTROLLER code=DATASTORE_TIMEOUT status=503");
        assertThat(messages().getLast()).contains("status=503");
        Phase7RequestDiagnostics.failure(Phase7RequestDiagnostics.Source.JWT_REVOCATION,
                new org.springframework.dao.QueryTimeoutException("private-token-key-SQL"));
        assertThat(messages()).hasSize(3);
        assertThat(String.join("\n", messages())).doesNotContain("private");
    }

    @Test
    void jwt503EmitsFixedFailureInsideValidatedFilter() throws Exception {
        var jwt = org.mockito.Mockito.mock(com.ticketing.backend.global.util.JwtUtil.class);
        var revoke = org.mockito.Mockito.mock(com.ticketing.backend.domain.auth.service.TokenRevocationService.class);
        var claims = org.mockito.Mockito.mock(io.jsonwebtoken.Claims.class);
        org.mockito.Mockito.when(jwt.parseIfValid("private-token")).thenReturn(java.util.Optional.of(claims));
        org.mockito.Mockito.when(jwt.isAccessToken(claims)).thenReturn(true);
        org.mockito.Mockito.when(revoke.isRevoked("private-token"))
                .thenThrow(new org.springframework.dao.QueryTimeoutException("private-token-key-SQL"));
        var auth = new com.ticketing.backend.global.filter.JwtAuthenticationFilter(jwt, revoke,
                new com.fasterxml.jackson.databind.ObjectMapper());
        var request = markedRequest();
        request.addHeader("Authorization", "Bearer private-token");
        var response = new MockHttpServletResponse();
        org.springframework.security.core.context.SecurityContextHolder.clearContext();
        try {
            filter.doFilter(request, response, (req, res) -> auth.doFilter(req, res,
                    (nextReq, nextRes) -> { throw new AssertionError("must fail closed"); }));
        } finally {
            org.springframework.security.core.context.SecurityContextHolder.clearContext();
        }
        assertThat(response.getStatus()).isEqualTo(503);
        assertThat(response.getHeader("Retry-After")).isEqualTo("1");
        assertThat(messages()).hasSize(3);
        assertThat(messages().get(1)).endsWith("source=JWT_REVOCATION code=REDIS_TIMEOUT status=503");
        assertThat(String.join("\n", messages())).doesNotContain("private");
        captured.list.clear();
        var invalid = markedRequest();
        invalid.setParameter("phase7Request", "private-invalid");
        filter.doFilter(invalid, new MockHttpServletResponse(), (req, res) ->
                Phase7RequestDiagnostics.failure(Phase7RequestDiagnostics.Source.JWT_REVOCATION,
                        new org.springframework.dao.QueryTimeoutException("private")));
        assertThat(messages()).isEmpty();
    }

    private void invokeIgnored(MockHttpServletRequest request) throws Exception {
        filter.doFilter(request, new MockHttpServletResponse(),
                (req, res) -> Phase7RequestDiagnostics.record(Phase7RequestDiagnostics.Event.CREATED, 1));
    }

    private MockHttpServletRequest markedRequest() {
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/api/queue/enter");
        request.setParameter("phase7Request", NONCE);
        request.addHeader("traceparent", "00-" + NONCE + "-123456789abcdef0-01");
        return request;
    }

    private List<String> messages() {
        return captured.list.stream().map(ILoggingEvent::getFormattedMessage).toList();
    }
}
