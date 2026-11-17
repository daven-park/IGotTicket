package com.ticketing.backend.global.filter;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class QueueAdmissionFilterTest {
    private final QueueAdmissionService admissions = mock(QueueAdmissionService.class);
    private final QueueAdmissionFilter filter = new QueueAdmissionFilter(admissions, new ObjectMapper());

    @AfterEach
    void clearSecurityContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void onlyBookingCreationIsFiltered() {
        assertThat(filter.shouldNotFilter(new MockHttpServletRequest("POST", "/api/bookings"))).isFalse();
        assertThat(filter.shouldNotFilter(new MockHttpServletRequest("GET", "/api/bookings"))).isTrue();
        assertThat(filter.shouldNotFilter(new MockHttpServletRequest("DELETE", "/api/bookings/1"))).isTrue();
        assertThat(filter.shouldNotFilter(new MockHttpServletRequest("POST", "/api/queue/enter"))).isTrue();
    }

    @Test
    void anonymousRequestDelegatesAuthenticationWithoutClaimingAdmission() throws Exception {
        SecurityContextHolder.clearContext();
        var request = request(UUID.randomUUID().toString());
        var chain = new MockFilterChain();
        filter.doFilter(request, new MockHttpServletResponse(), chain);
        assertThat(chain.getRequest()).isSameAs(request);
        verifyNoInteractions(admissions);
    }

    @Test
    void missingTokenLeavesQueueDecisionToControllerWithoutConsumingBody() throws Exception {
        authenticate();
        for (String token : new String[]{null, " "}) {
            var request = request(token);
            byte[] body = "{\"concertId\":7,\"seatId\":9}".getBytes(java.nio.charset.StandardCharsets.UTF_8);
            request.setContent(body);
            var chain = new MockFilterChain();
            filter.doFilter(request, new MockHttpServletResponse(), chain);
            assertThat(chain.getRequest()).isSameAs(request);
            assertThat(request.getInputStream().readAllBytes()).isEqualTo(body);
        }
        verifyNoInteractions(admissions);
    }

    @Test
    void validTokenAttachesVerifiedAdmissionBeforeController() throws Exception {
        authenticate();
        String token = UUID.randomUUID().toString();
        QueueAdmission admission = new QueueAdmission(UUID.randomUUID(), 1L, 7L, token);
        when(admissions.validate(token, 1L)).thenReturn(admission);
        var request = request(token);
        var chain = new MockFilterChain();
        filter.doFilter(request, new MockHttpServletResponse(), chain);
        assertThat(request.getAttribute(QueueAdmissionFilter.QUEUE_ADMISSION_ATTRIBUTE)).isSameAs(admission);
        assertThat(chain.getRequest()).isSameAs(request);
        verify(admissions).validate(token, 1L);
        verifyNoMoreInteractions(admissions);
    }

    @Test
    void deniedTokenReturnsJsonForbiddenWithoutInvokingController() throws Exception {
        authenticate();
        String token = UUID.randomUUID().toString();
        when(admissions.validate(token, 1L)).thenThrow(new QueueAdmissionDeniedException("denied"));
        var response = new MockHttpServletResponse();
        var chain = new MockFilterChain();
        filter.doFilter(request(token), response, chain);
        assertThat(response.getStatus()).isEqualTo(403);
        assertThat(response.getContentType()).startsWith("application/json");
        var json = new ObjectMapper().readTree(response.getContentAsString());
        assertThat(json.get("success").asBoolean()).isFalse();
        assertThat(json.get("message").asText()).isEqualTo("denied");
        assertThat(chain.getRequest()).isNull();
    }

    @Test
    void redisTimeoutNeverContinuesToBookingController() {
        authenticate();
        String token = UUID.randomUUID().toString();
        QueryTimeoutException failure = new QueryTimeoutException("test timeout");
        when(admissions.validate(token, 1L)).thenThrow(failure);
        var chain = new MockFilterChain();
        assertThatThrownBy(() -> filter.doFilter(request(token), new MockHttpServletResponse(), chain)).isSameAs(failure);
        assertThat(chain.getRequest()).isNull();
    }

    private MockHttpServletRequest request(String token) {
        var request = new MockHttpServletRequest("POST", "/api/bookings");
        if (token != null) request.addHeader("X-Queue-Token", token);
        return request;
    }

    private void authenticate() {
        var user = AuthenticatedUser.fromClaims(1L, "queue-filter@example.test", UserRole.USER.name());
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(user, null, user.getAuthorities()));
    }
}
