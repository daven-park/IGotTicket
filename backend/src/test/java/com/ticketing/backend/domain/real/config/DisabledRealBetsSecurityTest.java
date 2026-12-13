package com.ticketing.backend.domain.real.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.MapPropertySource;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

import java.util.List;
import java.util.Map;

import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

@DisplayName("UIR-BET-01")
class DisabledRealBetsSecurityTest {

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {"off", "0", "false", "typo", "TRUE", " true ", "yes", "1"})
    @DisplayName("keeps bets disabled for any value other than true")
    void keepsBetsDisabled(String value) {
        withFlag(new WebApplicationContextRunner()
                        .withUserConfiguration(WebSecurityTestConfig.class, DisabledRealBetsSecurity.class)
                        .withBean(ObjectMapper.class, ObjectMapper::new), "real.bet.enabled", value)
                .run(context -> {
                    var mvc = webAppContextSetup(context).apply(springSecurity()).build();
                    for (var request : List.of(get("/api/real/rooms/1/bet"), post("/api/real/rooms/1/bet"),
                            get("/api/points/bets/monthly"))) {
                        mvc.perform(request).andExpect(status().isNotFound());
                        mvc.perform(request.header("Authorization", "Bearer invalid")).andExpect(status().isNotFound());
                    }
                });
    }

    static WebApplicationContextRunner withFlag(WebApplicationContextRunner runner, String key, String value) {
        return value == null ? runner : runner.withInitializer(context ->
                context.getEnvironment().getPropertySources()
                        .addFirst(new MapPropertySource("flag-test", Map.of(key, value))));
    }

    @TestConfiguration(proxyBeanMethods = false)
    @EnableWebMvc
    @EnableWebSecurity
    static class WebSecurityTestConfig {

        @Bean
        SecurityFilterChain authenticatedFilterChain(HttpSecurity http) throws Exception {
            return http.csrf(AbstractHttpConfigurer::disable)
                    .exceptionHandling(exceptions ->
                            exceptions.authenticationEntryPoint(new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)))
                    .authorizeHttpRequests(authorize -> authorize.anyRequest().authenticated())
                    .build();
        }
    }
}
