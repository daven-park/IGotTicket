package com.ticketing.backend.domain.real.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Conditional;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.filter.CorsFilter;

@Configuration(proxyBeanMethods = false)
@Conditional(RealFeatureFlags.PublicRoundsDisabled.class)
class DisabledRealRoundsSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain disabledRealRoundsFilterChain(HttpSecurity http, ObjectMapper mapper) throws Exception {
        return http.securityMatcher("/api/real/rounds/**")
                .csrf(AbstractHttpConfigurer::disable)
                .cors(Customizer.withDefaults())
                .addFilterAfter((request, response, chain) -> {
                    var httpResponse = (HttpServletResponse) response;
                    httpResponse.setStatus(HttpServletResponse.SC_NOT_FOUND);
                    httpResponse.setContentType(MediaType.APPLICATION_JSON_VALUE);
                    mapper.writeValue(httpResponse.getOutputStream(), ApiResponse.failure("공용 회차를 찾을 수 없습니다."));
                }, CorsFilter.class)
                .build();
    }
}
