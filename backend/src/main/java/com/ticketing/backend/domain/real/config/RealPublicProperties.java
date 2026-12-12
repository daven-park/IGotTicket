package com.ticketing.backend.domain.real.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public record RealPublicProperties(boolean enabled, int intervalMinutes, int leadMinutes) {

    public RealPublicProperties(
            @Value("${real.public.enabled:false}") boolean enabled,
            @Value("${real.public.interval-minutes:30}") int intervalMinutes,
            @Value("${real.public.lead-minutes:30}") int leadMinutes) {
        if (intervalMinutes <= 0 || leadMinutes <= 0) {
            throw new IllegalArgumentException("공용 회차 주기와 준비 시간은 양수여야 합니다.");
        }
        this.enabled = enabled;
        this.intervalMinutes = intervalMinutes;
        this.leadMinutes = leadMinutes;
    }
}
