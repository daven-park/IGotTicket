package com.ticketing.backend.global.filter;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class JwtAuthenticationFilterContractTest {
    private final JwtUtil jwt = new JwtUtil(UUID.randomUUID().toString() + UUID.randomUUID(), 60_000, 120_000);
    private final TokenRevocationService revocations = mock(TokenRevocationService.class);
    private final JwtAuthenticationFilter filter = new JwtAuthenticationFilter(jwt, revocations, new ObjectMapper());

    @BeforeEach
    @AfterEach
    void clearContext() { SecurityContextHolder.clearContext(); }

    @Test
    void authenticatesAccessTokenWithIdentityAndAuthority() throws Exception {
        String token = jwt.createAccessToken(19L, "filter@example.test", "ADMIN");
        var request = new MockHttpServletRequest("GET", "/api/users/me");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer " + token);
        var chain = pass(request);
        var authentication = SecurityContextHolder.getContext().getAuthentication();
        assertThat(authentication.isAuthenticated()).isTrue();
        assertThat(authentication.getPrincipal()).isInstanceOf(AuthenticatedUser.class);
        var principal = (AuthenticatedUser) authentication.getPrincipal();
        assertThat(principal.getId()).isEqualTo(19L);
        assertThat(principal.getUsername()).isEqualTo("filter@example.test");
        assertThat(principal.getAuthorities()).extracting("authority").containsExactly("ROLE_ADMIN");
        assertThat(chain.getRequest()).isSameAs(request);
        verify(revocations).isRevoked(token);
    }

    @Test
    void revokedAccessTokenDoesNotCreateAuthentication() throws Exception {
        String token = jwt.createAccessToken(19L, "filter@example.test", "USER");
        when(revocations.isRevoked(token)).thenReturn(true);
        var request = new MockHttpServletRequest("GET", "/api/users/me");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer " + token);
        assertThat(pass(request).getRequest()).isSameAs(request);
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
    }

    @Test
    void missingMalformedAndRefreshCredentialsDoNotAuthenticateOrQueryRedis() throws Exception {
        for (String credential : List.of("", "Basic invalid", "Bearer invalid", "Bearer " + jwt.createRefreshToken(19L))) {
            var request = new MockHttpServletRequest("GET", "/api/users/me");
            request.addHeader(HttpHeaders.AUTHORIZATION, credential);
            assertThat(pass(request).getRequest()).isSameAs(request);
            assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        }
        verifyNoInteractions(revocations);
    }

    @Test
    void keepsExistingSecurityContextWithoutRevocationLookup() throws Exception {
        var existing = new UsernamePasswordAuthenticationToken("existing", null, List.of());
        SecurityContextHolder.getContext().setAuthentication(existing);
        var request = new MockHttpServletRequest("GET", "/api/users/me");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer " + jwt.createAccessToken(19L, "filter@example.test", "USER"));
        pass(request);
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isSameAs(existing);
        verifyNoInteractions(revocations);
    }

    @Test
    void acceptsQueryCredentialForSseGet() throws Exception {
        var request = new MockHttpServletRequest("GET", "/api/queue/status/test-session");
        request.setParameter("token", jwt.createAccessToken(19L, "filter@example.test", "USER"));
        pass(request);
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNotNull();
    }

    @Test
    void ignoresQueryCredentialsOnOtherRoutesAndNonGetRequests() throws Exception {
        for (String path : List.of("/api/users/me", "/api/queue/token/test-session")) {
            var request = new MockHttpServletRequest("GET", path);
            request.setParameter("token", jwt.createAccessToken(19L, "filter@example.test", "USER"));
            pass(request);
            assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        }
        var post = new MockHttpServletRequest("POST", "/api/queue/status/test-session");
        post.setParameter("token", jwt.createAccessToken(19L, "filter@example.test", "USER"));
        pass(post);
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        verifyNoInteractions(revocations);
    }

    @Test
    void snapshotQueryTokenDoesNotAuthenticate() throws Exception {
        for (String path : List.of("/api/queue/status/", "/api/queue/status/" + UUID.randomUUID() + "/snapshot",
                "/api/queue/status/" + UUID.randomUUID() + "/extra")) {
            var request = new MockHttpServletRequest("GET", path);
            request.setParameter("token", jwt.createAccessToken(19L, "filter@example.test", "USER"));
            assertThat(pass(request).getRequest()).isSameAs(request);
            assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        }
        verifyNoInteractions(revocations);
    }

    @Test
    void bearerHeaderTakesPrecedenceOverSseQueryToken() throws Exception {
        var request = new MockHttpServletRequest("GET", "/api/queue/status/test-session");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer invalid");
        request.setParameter("token", jwt.createAccessToken(19L, "filter@example.test", "USER"));
        pass(request);
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        verifyNoInteractions(revocations);
    }

    private MockFilterChain pass(MockHttpServletRequest request) throws Exception {
        var chain = new MockFilterChain();
        filter.doFilter(request, new MockHttpServletResponse(), chain);
        return chain;
    }
}
