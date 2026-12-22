package com.ticketing.backend.global.config;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

import static com.ticketing.backend.domain.point.controller.InternalPointsController.CHALLENGE_PATH;
import static com.ticketing.backend.domain.point.controller.InternalPointsController.SETTLEMENT_PATH;

final class PracticePointsBridgeFilter extends OncePerRequestFilter {
    private final PathPatternRequestMatcher grant =
            PathPatternRequestMatcher.withDefaults().matcher(HttpMethod.POST, CHALLENGE_PATH);
    private final PathPatternRequestMatcher settle =
            PathPatternRequestMatcher.withDefaults().matcher(HttpMethod.POST, SETTLEMENT_PATH);
    private final byte[] secret;

    PracticePointsBridgeFilter(String secret) {
        if (!secret.matches("[A-Za-z0-9_-]{32,128}")) {
            throw new IllegalArgumentException("Invalid service credential configuration");
        }
        this.secret = secret.getBytes(StandardCharsets.US_ASCII);
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return !grant.matches(request) && !settle.matches(request);
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String supplied = request.getHeader("X-Practice-Service");
        if (!request.isSecure() || request.getAttribute("jakarta.servlet.request.ssl_session_id") == null
                || supplied == null || !MessageDigest.isEqual(secret, supplied.getBytes(StandardCharsets.UTF_8))) {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            return;
        }
        chain.doFilter(request, response);
    }
}
