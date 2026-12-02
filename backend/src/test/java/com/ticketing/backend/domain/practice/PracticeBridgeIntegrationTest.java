package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import java.util.UUID;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class PracticeBridgeIntegrationTest extends IntegrationTestSupport {
    static final String serviceCredential = UUID.randomUUID().toString();
    @DynamicPropertySource
    static void bridge(DynamicPropertyRegistry properties) {
        properties.add("practice.bridge.enabled", () -> "true");
        properties.add("practice.bridge.secret", () -> serviceCredential);
    }
    @Autowired MockMvc mvc;
    @Autowired JwtUtil jwt;
    @Autowired TokenRevocationService revocations;

    @Test void GAME03_revokedCallerLosesAccessImmediately() throws Exception {
        String token = jwt.createAccessToken(19L, "fixture@example.test", "USER");
        var request = post("/internal/practice/identity").secure(true)
                .requestAttr("jakarta.servlet.request.ssl_session_id", "synthetic")
                .header("X-Practice-Service", serviceCredential)
                .header("Authorization", "Bearer " + token);
        mvc.perform(request).andExpect(status().isOk()).andExpect(content().string("19"));
        revocations.revoke(token);
        mvc.perform(request).andExpect(status().isUnauthorized());
    }
}
