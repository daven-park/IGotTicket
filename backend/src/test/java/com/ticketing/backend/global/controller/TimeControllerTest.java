package com.ticketing.backend.global.controller;

import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorConfig;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import com.ticketing.backend.domain.practice.config.PracticeQueryTimeConfig;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.global.config.JacksonConfig;
import com.ticketing.backend.global.config.WebSecurityConfig;
import com.ticketing.backend.global.filter.JwtAuthenticationFilter;
import com.ticketing.backend.global.filter.QueueAdmissionFilter;
import com.ticketing.backend.global.security.RestAccessDeniedHandler;
import com.ticketing.backend.global.security.RestAuthenticationEntryPoint;
import com.ticketing.backend.global.util.JwtUtil;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.RestController;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(useDefaultFilters = false, properties = "cors.allowed-origins=http://localhost")
@ContextConfiguration(classes = TimeControllerTest.FixedClockConfig.class)
@Import({WebSecurityConfig.class, JacksonConfig.class, JwtAuthenticationFilter.class, QueueAdmissionFilter.class,
        RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
class TimeControllerTest {
    private static final long SERVER_EPOCH_MS = 1_787_254_683_123L;

    @Autowired MockMvc mvc;
    @MockitoBean JwtUtil jwtUtil;
    @MockitoBean TokenRevocationService tokenRevocationService;
    @MockitoBean QueueAdmissionService queueAdmissionService;

    @Test
    @DisplayName("UIR-CLOCK-01 returns the server clock epoch millis without authentication")
    void getTime_withoutAuthentication_returnsFixedEpochMillis() throws Exception {
        mvc.perform(get("/api/time"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.serverEpochMs").value(SERVER_EPOCH_MS));
    }

    @Test
    @DisplayName("UIR-CLOCK-01 shares the core clock with practice and the aggregator")
    void clocks_coreContext_useSameInstance() {
        new ApplicationContextRunner()
                .withUserConfiguration(PracticeQueryTimeConfig.class, ConcertAggregatorConfig.class)
                .withBean(ConcertAggregatorProperties.class, () -> new ConcertAggregatorProperties(
                        false, "test-agent", Duration.ofSeconds(2), Duration.ofSeconds(1), Duration.ofMinutes(10), Map.of()))
                .run(context -> {
                    Clock shared = context.getBean("serverClock", Clock.class);
                    assertThat(context.getBean("practiceClock", Clock.class)).isSameAs(shared);
                    assertThat(context.getBean("aggregatorClock", Clock.class)).isSameAs(shared);
                });
    }

    @Test
    @DisplayName("UIR-CLOCK-01 uses the system clock when practice runs standalone")
    void clock_standalonePractice_usesSystemZone() {
        new ApplicationContextRunner()
                .withUserConfiguration(PracticeQueryTimeConfig.class)
                .run(context -> {
                    assertThat(context).doesNotHaveBean("serverClock");
                    assertThat(context.getBean("practiceClock", Clock.class).getZone()).isEqualTo(ZoneId.systemDefault());
                });
    }

    @TestConfiguration(proxyBeanMethods = false)
    @ComponentScan(basePackageClasses = TimeControllerTest.class, useDefaultFilters = false,
            includeFilters = @ComponentScan.Filter(RestController.class))
    static class FixedClockConfig {
        @Bean("serverClock")
        Clock fixedClock() {
            return Clock.fixed(Instant.ofEpochMilli(SERVER_EPOCH_MS), ZoneOffset.UTC);
        }

        @Bean("practiceClock")
        Clock unrelatedClock() {
            return Clock.fixed(Instant.EPOCH, ZoneOffset.UTC);
        }
    }
}
