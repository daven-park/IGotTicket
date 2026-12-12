package com.ticketing.backend.domain.real.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Clock;

@Configuration
class RealModeTimeConfig {

    @Bean
    Clock realClock() {
        return Clock.systemUTC();
    }
}
