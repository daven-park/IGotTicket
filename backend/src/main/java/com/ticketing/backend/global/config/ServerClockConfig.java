package com.ticketing.backend.global.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Clock;

@Configuration(proxyBeanMethods = false)
public class ServerClockConfig {

    @Bean({"serverClock", "aggregatorClock"})
    public Clock serverClock() {
        return Clock.systemDefaultZone();
    }
}
