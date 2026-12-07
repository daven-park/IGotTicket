package com.ticketing.catalog;

import com.ticketing.backend.domain.aggregator.controller.ExternalConcertController;
import com.ticketing.backend.domain.aggregator.entity.ExternalConcert;
import com.ticketing.backend.domain.aggregator.repository.ExternalConcertRepository;
import com.ticketing.backend.domain.aggregator.service.ExternalConcertQueryService;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.flyway.autoconfigure.FlywayDataSource;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.boot.persistence.autoconfigure.EntityScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

import org.springframework.util.StringUtils;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.filter.CorsFilter;

import java.util.List;
import java.util.regex.Pattern;

@SpringBootApplication(proxyBeanMethods = false)
@Import({ExternalConcertController.class, ExternalConcertQueryService.class})
@EntityScan(basePackageClasses = ExternalConcert.class)
@EnableJpaRepositories(basePackageClasses = ExternalConcertRepository.class)
public class CatalogApplication {

    private static final String LABEL_END = "(?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?";
    private static final String DNS_NAME = "(?:[A-Za-z0-9]" + LABEL_END + "\\.)*[A-Za-z]" + LABEL_END;
    private static final String OCTET = "(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])";
    private static final Pattern HOST = Pattern.compile(DNS_NAME + "|(?:" + OCTET + "\\.){3}" + OCTET);

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @Bean
    CorsFilter catalogCors(@Value("${cors.allowed-origins}") String origins) {
        var cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(StringUtils.tokenizeToStringArray(origins, ",")));
        cors.setAllowedMethods(List.of("GET", "OPTIONS"));
        cors.setAllowedHeaders(List.of("*"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(3600L);
        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/external-concerts", cors);
        return new CorsFilter(source);
    }

    @Bean
    @FlywayDataSource
    HikariDataSource catalogDataSource(
            @Value("${catalog.db.host}") String host,
            @Value("${catalog.db.port:5432}") int port,
            @Value("${catalog.db.username}") String username,
            @Value("${catalog.db.password}") String password
    ) {
        if (host.length() > 253 || !HOST.matcher(host).matches()) {
            throw new IllegalArgumentException("Invalid catalog database host");
        }
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .url("jdbc:postgresql://%s:%d/external_concert_catalog".formatted(host, port))
                .username(username)
                .password(password)
                .build();
    }
}
