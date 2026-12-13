package com.ticketing.backend.domain.real.config;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public record RealPublicProperties(boolean enabled, int intervalMinutes, int leadMinutes) {

    @Autowired
    public RealPublicProperties(
            Environment environment,
            @Value("${real.public.interval-minutes:30}") int intervalMinutes,
            @Value("${real.public.lead-minutes:30}") int leadMinutes) {
        this(RealFeatureFlags.publicRoundsEnabled(environment), intervalMinutes, leadMinutes);
    }

    public RealPublicProperties {
        if (intervalMinutes <= 0 || leadMinutes <= 0) {
            throw new IllegalArgumentException("공용 회차 주기와 준비 시간은 양수여야 합니다.");
        }
    }
}
