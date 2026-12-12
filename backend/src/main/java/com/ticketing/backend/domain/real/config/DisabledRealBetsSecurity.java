package com.ticketing.backend.domain.real.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.filter.CorsFilter;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(name = "real.bet.enabled", havingValue = "false", matchIfMissing = true)
class DisabledRealBetsSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain disabledRealBetsFilterChain(HttpSecurity http, ObjectMapper mapper) throws Exception {
        return http.securityMatcher("/api/real/rooms/*/bet", "/api/points/bets/monthly")
                .csrf(AbstractHttpConfigurer::disable)
                .cors(Customizer.withDefaults())
                .addFilterAfter((request, response, chain) -> {
                    var httpResponse = (HttpServletResponse) response;
                    httpResponse.setStatus(HttpServletResponse.SC_NOT_FOUND);
                    httpResponse.setContentType(MediaType.APPLICATION_JSON_VALUE);
                    mapper.writeValue(httpResponse.getOutputStream(), ApiResponse.failure("배수 도전을 찾을 수 없습니다."));
                }, CorsFilter.class)
                .build();
    }
}
