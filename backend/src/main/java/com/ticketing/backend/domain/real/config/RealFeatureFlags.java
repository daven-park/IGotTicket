package com.ticketing.backend.domain.real.config;

import org.springframework.context.annotation.Condition;
import org.springframework.context.annotation.ConditionContext;
import org.springframework.core.env.Environment;
import org.springframework.core.type.AnnotatedTypeMetadata;

public final class RealFeatureFlags {

    private RealFeatureFlags() {
    }

    public static boolean publicRoundsEnabled(Environment environment) {
        return "true".equals(environment.getProperty("real.public.enabled"));
    }

    public static class PublicRoundsEnabled implements Condition {
        @Override
        public boolean matches(ConditionContext context, AnnotatedTypeMetadata metadata) {
            return publicRoundsEnabled(context.getEnvironment());
        }
    }

    static class PublicRoundsDisabled implements Condition {
        @Override
        public boolean matches(ConditionContext context, AnnotatedTypeMetadata metadata) {
            return !publicRoundsEnabled(context.getEnvironment());
        }
    }

    static class BetsDisabled implements Condition {
        @Override
        public boolean matches(ConditionContext context, AnnotatedTypeMetadata metadata) {
            return !"true".equals(context.getEnvironment().getProperty("real.bet.enabled"));
        }
    }
}
