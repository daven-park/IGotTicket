package com.ticketing.backend.global.observability;

import io.lettuce.core.resource.ClientResources;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import java.nio.file.Path;

@Configuration(proxyBeanMethods = false)
@Profile("(dev | phase7-fixture) & !prod & !production")
@ConditionalOnProperty(name = "phase7.numeric.enabled", havingValue = "true")
@ConditionalOnProperty(name = "spring.task.scheduling.enabled", havingValue = "true", matchIfMissing = true)
public class Phase7NumericConfiguration {
    @Bean(initMethod = "start", destroyMethod = "close")
    Phase7NumericMonitor phase7NumericMonitor(@Value("${phase7.numeric.repository}") String repository) {
        var log = LoggerFactory.getLogger(Phase7NumericMonitor.class);
        return new Phase7NumericMonitor(Path.of(repository), row -> log.info("phase7_numeric {}", row));
    }

    @Bean
    static BeanPostProcessor phase7ClientResourcesDiagnostics(Phase7NumericMonitor monitor) {
        return new BeanPostProcessor() {
            @Override public Object postProcessAfterInitialization(Object bean, String name) {
                return bean instanceof ClientResources resources ? monitor.redis().decorate(resources) : bean;
            }
        };
    }
}
