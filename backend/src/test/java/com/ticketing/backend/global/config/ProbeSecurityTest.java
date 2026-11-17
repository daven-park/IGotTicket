package com.ticketing.backend.global.config;

import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.global.filter.JwtAuthenticationFilter;
import com.ticketing.backend.global.filter.QueueAdmissionFilter;
import com.ticketing.backend.global.security.RestAccessDeniedHandler;
import com.ticketing.backend.global.security.RestAuthenticationEntryPoint;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = ProbeSecurityTest.ProbeController.class,
        properties = "cors.allowed-origins=http://localhost")
@Import({WebSecurityConfig.class, JacksonConfig.class, JwtAuthenticationFilter.class,
        QueueAdmissionFilter.class, RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class,
        ProbeSecurityTest.ProbeController.class})
class ProbeSecurityTest {
    @Autowired MockMvc mvc;
    @MockitoBean JwtUtil jwtUtil;
    @MockitoBean TokenRevocationService tokenRevocationService;
    @MockitoBean QueueAdmissionService queueAdmissionService;

    @Test
    void kubeletCanReadExactProbePathsWithoutJwtOrRedisAuthentication() throws Exception {
        for (String path : new String[]{"/actuator/health/liveness", "/actuator/health/readiness"}) {
            mvc.perform(get(path)).andExpect(status().isOk());
        }
        verifyNoInteractions(tokenRevocationService, queueAdmissionService);
    }

    @Test
    void otherHealthDetailsAndPrivateApisStillRequireAuthentication() throws Exception {
        for (String path : new String[]{"/actuator/health/db", "/actuator/env", "/api/queue/test"}) {
            mvc.perform(get(path)).andExpect(status().isUnauthorized());
        }
    }

    @Test
    void allowsCorsPreflightFromConfiguredOrigin() throws Exception {
        mvc.perform(options("/api/queue/test")
                        .with(request -> { request.setServerPort(8080); return request; })
                        .header("Origin", "http://localhost")
                        .header("Access-Control-Request-Method", "GET")
                        .header("Access-Control-Request-Headers", "Authorization,X-Queue-Token"))
                .andExpect(status().isOk())
                .andExpect(header().string("Access-Control-Allow-Origin", "http://localhost"))
                .andExpect(header().string("Access-Control-Allow-Credentials", "true"));
        verifyNoInteractions(tokenRevocationService, queueAdmissionService);
    }

    @Test
    void rejectsCorsPreflightFromUnconfiguredOrigin() throws Exception {
        mvc.perform(options("/api/queue/test").header("Origin", "https://untrusted.example")
                        .header("Access-Control-Request-Method", "GET"))
                .andExpect(status().isForbidden())
                .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void ordinaryUserCannotAccessAdminRoutesOrCreateConcerts() throws Exception {
        mvc.perform(get("/api/admin/test"))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.success").value(false));
        mvc.perform(post("/api/concerts"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanAccessAdminRoutesAndCreateConcerts() throws Exception {
        mvc.perform(get("/api/admin/test")).andExpect(status().isOk());
        mvc.perform(post("/api/concerts")).andExpect(status().isOk());
    }

    @Test
    void authenticationErrorsUseJsonContract() throws Exception {
        mvc.perform(get("/api/queue/test"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").value("인증이 필요합니다."));
    }

    @RestController
    static class ProbeController {
        @GetMapping({"/actuator/health/liveness", "/actuator/health/readiness",
                "/actuator/health/db", "/actuator/env", "/api/queue/test"})
        String probe() { return "ok"; }

        @GetMapping("/api/admin/test")
        String admin() { return "admin"; }

        @PostMapping("/api/concerts")
        String createConcert() { return "created"; }
    }
}
