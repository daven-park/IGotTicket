package com.ticketing.backend.domain.point.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Clock;

@Configuration(proxyBeanMethods = false)
public class PointsTimeConfig {

    @Bean
    Clock pointsClock() {
        return Clock.systemUTC();
    }
}
