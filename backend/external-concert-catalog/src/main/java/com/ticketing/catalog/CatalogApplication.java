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

@SpringBootApplication(proxyBeanMethods = false)
@Import({ExternalConcertController.class, ExternalConcertQueryService.class})
@EntityScan(basePackageClasses = ExternalConcert.class)
@EnableJpaRepositories(basePackageClasses = ExternalConcertRepository.class)
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @Bean
    @FlywayDataSource
    HikariDataSource catalogDataSource(
            @Value("${catalog.db.host}") String host,
            @Value("${catalog.db.port:5432}") int port,
            @Value("${catalog.db.username}") String username,
            @Value("${catalog.db.password}") String password
    ) {
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .url("jdbc:postgresql://%s:%d/external_concert_catalog".formatted(host, port))
                .username(username)
                .password(password)
                .build();
    }
}
