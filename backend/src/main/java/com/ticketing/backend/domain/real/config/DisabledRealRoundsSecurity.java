package com.ticketing.backend.domain.real.config;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(name = "real.public.enabled", havingValue = "false", matchIfMissing = true)
class DisabledRealRoundsSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain disabledRealRoundsFilterChain(HttpSecurity http) throws Exception {
        // Let the feature gate return 404 before authentication, including anonymous lobby requests.
        return http.securityMatcher("/api/real/rounds/**")
                .csrf(AbstractHttpConfigurer::disable)
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(authorize -> authorize.anyRequest().permitAll())
                .build();
    }
}
