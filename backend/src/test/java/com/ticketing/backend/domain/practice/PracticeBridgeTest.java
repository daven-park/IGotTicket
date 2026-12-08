package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practicebridge.PracticeBridge;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.server.ResponseStatusException;

import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class PracticeBridgeTest {
    private final String secret = UUID.randomUUID().toString();
    private final UserRepository users = mock(UserRepository.class);
    private final PracticeBridge bridge = new PracticeBridge(secret, users);
    private final MockHttpServletRequest req = new MockHttpServletRequest();

    private void tls() {
        req.setSecure(true);
        req.setAttribute("jakarta.servlet.request.ssl_session_id", "synthetic");
    }

    @Test void GAME04_requiresDirectTlsAndServiceCredential() {
        req.addHeader("X-Practice-Service", secret);
        req.addHeader("X-Forwarded-Proto", "https");
        assertThatThrownBy(() -> bridge.names(req)).isInstanceOf(ResponseStatusException.class);
        tls();
        req.removeHeader("X-Practice-Service");
        assertThatThrownBy(() -> bridge.names(req)).isInstanceOf(ResponseStatusException.class);
        req.addHeader("X-Practice-Service", "incorrect");
        assertThatThrownBy(() -> bridge.identity(req, null)).isInstanceOf(ResponseStatusException.class);
        verifyNoInteractions(users);
    }

    @Test void GAME03_requiresVerifiedPrincipalAndReturnsOnlyId() {
        tls();
        req.addHeader("X-Practice-Service", secret);
        req.addHeader("X-User-Id", "777");
        assertThatThrownBy(() -> bridge.identity(req, null)).isInstanceOf(ResponseStatusException.class);
        var principal = AuthenticatedUser.fromClaims(9L, "synthetic@example.test", "USER");
        assertThat(bridge.identity(req, principal)).isEqualTo(9L);
    }

    @Test void GAME04_rejectsWeakConfigurationAndSpoofedTls() {
        assertThatThrownBy(() -> new PracticeBridge("short", users)).isInstanceOf(IllegalArgumentException.class);
        req.setSecure(true);
        req.addHeader("X-Practice-Service", secret);
        assertThatThrownBy(() -> bridge.names(req)).isInstanceOf(ResponseStatusException.class);
    }

    @Test void GAME03_rejectsInvalidPrincipalIds() {
        tls();
        req.addHeader("X-Practice-Service", secret);
        for (Long id : new Long[]{null, 0L}) {
            assertThatThrownBy(() -> bridge.identity(req, AuthenticatedUser.fromClaims(id, "", "USER")))
                    .isInstanceOf(ResponseStatusException.class);
        }
    }

    @Test void omitsLegacyNamesOutsideCurrentWriteContract() {
        tls();
        req.addHeader("X-Practice-Service", secret);
        req.addHeader("X-Practice-Ids", "1,2,3");
        var ids = java.util.List.of(1L, 2L, 3L);
        String boundary = "x".repeat(50);
        when(users.publicNames(ids)).thenReturn(java.util.Map.of(1L, boundary, 2L, " ", 3L, "x".repeat(51)));
        assertThat(bridge.names(req)).isEqualTo(java.util.Map.of(1L, boundary));
    }

    @Test void GAME05_rejectsOversizedAndMalformedBatches() {
        tls();
        req.addHeader("X-Practice-Service", secret);
        assertThatThrownBy(() -> bridge.names(req)).isInstanceOf(ResponseStatusException.class);
        for (String ids : new String[]{"1".repeat(1000), "9999999999999999999", "", "0", "-1", "1,x", "1,".repeat(50) + "1"}) {
            req.removeHeader("X-Practice-Ids");
            req.addHeader("X-Practice-Ids", ids);
            assertThatThrownBy(() -> bridge.names(req)).isInstanceOf(ResponseStatusException.class);
        }
        verifyNoInteractions(users);
    }
}
