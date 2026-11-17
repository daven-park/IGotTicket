package com.ticketing.backend.global.observability;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.Collections;
import java.util.List;
import java.util.regex.Pattern;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 10)
@ConditionalOnProperty(name = "phase7.request-diagnostics.enabled", havingValue = "true")
public class Phase7RequestDiagnosticsFilter extends OncePerRequestFilter {
    private static final Pattern NONCE = Pattern.compile("[0-9a-f]{32}");
    // Diagnostic correlation is independent of the OpenTelemetry sampled bit.
    private static final Pattern TRACEPARENT = Pattern.compile("00-[0-9a-f]{32}-[0-9a-f]{16}-0[01]");

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return !"POST".equals(request.getMethod()) || !"/api/queue/enter".equals(request.getRequestURI());
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain chain) throws ServletException, IOException {
        String nonce = checkedNonce(request);
        if (nonce == null) {
            chain.doFilter(request, response);
            return;
        }
        long start = System.nanoTime();
        try {
            Phase7RequestDiagnostics.begin(nonce);
            try {
                chain.doFilter(request, response);
            } catch (IOException | ServletException | RuntimeException error) {
                // The ERROR dispatch happens later: final HTTP status is unknown here.
                Phase7RequestDiagnostics.end(0, System.nanoTime() - start, false);
                throw error;
            }
            Phase7RequestDiagnostics.end(response.getStatus(), System.nanoTime() - start, true);
        } finally {
            Phase7RequestDiagnostics.clear();
        }
    }

    private String checkedNonce(HttpServletRequest request) {
        String[] values = request.getParameterValues("phase7Request");
        List<String> parents = Collections.list(request.getHeaders("traceparent"));
        if (values == null || values.length != 1 || values[0] == null || parents.size() != 1) {
            return null;
        }
        String nonce = values[0];
        String parent = parents.getFirst();
        if (!NONCE.matcher(nonce).matches() || nonce.equals("0".repeat(32))
                || !TRACEPARENT.matcher(parent).matches()
                || !nonce.equals(parent.substring(3, 35))
                || parent.substring(36, 52).equals("0".repeat(16))) {
            return null;
        }
        return nonce;
    }
}
