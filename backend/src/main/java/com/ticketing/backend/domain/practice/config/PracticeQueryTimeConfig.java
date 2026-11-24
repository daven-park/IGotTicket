package com.ticketing.backend.domain.practice.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Clock;

@Configuration(proxyBeanMethods = false)
public class PracticeQueryTimeConfig {
    @Bean("practiceClock")
    public Clock practiceClock() {
        return Clock.systemDefaultZone();
    }
}
