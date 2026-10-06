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
                "00-" + NONCE + "-123456789abcdef0-00")) {
            MockHttpServletRequest request = markedRequest();
            request.removeHeader("traceparent");
            request.addHeader("traceparent", parent);
            invokeIgnored(request);
        }
        assertThat(messages()).isEmpty();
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
