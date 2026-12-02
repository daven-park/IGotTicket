package com.ticketing.game;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.persistence.autoconfigure.EntityScan;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@SpringBootApplication(scanBasePackages = {"com.ticketing.game", "com.ticketing.backend.domain.practice"})
@EntityScan("com.ticketing.backend.domain.practice.entity")
@EnableJpaRepositories("com.ticketing.backend.domain.practice.repository")
public class GameApplication {
    public static void main(String[] args) {
        SpringApplication.run(GameApplication.class, args);
    }
}
