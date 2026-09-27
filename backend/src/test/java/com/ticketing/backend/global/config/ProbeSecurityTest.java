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
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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

    @RestController
    static class ProbeController {
        @GetMapping({"/actuator/health/liveness", "/actuator/health/readiness",
                "/actuator/health/db", "/actuator/env", "/api/queue/test"})
        String probe() { return "ok"; }
    }
}
