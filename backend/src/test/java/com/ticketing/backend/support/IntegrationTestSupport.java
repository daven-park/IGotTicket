package com.ticketing.backend.support;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
public abstract class IntegrationTestSupport {

    @Container
    static final PostgreSQLContainer postgres =
            // 개발 VM docker-compose와 동일한 PostgreSQL 메이저 버전
            new PostgreSQLContainer("postgres:16")
                    .withDatabaseName("ticketing")
                    .withUsername("ticketing")
                    .withPassword("ticketing");

    @Container
    static final GenericContainer<?> redis =
            // 개발 VM docker-compose와 동일한 Redis 메이저 버전·비밀번호 인증 방식
            new GenericContainer<>(DockerImageName.parse("redis:7"))
                    .withExposedPorts(6379)
                    .withCommand(
                            "redis-server",
                            "--requirepass", "test-password",
                            "--appendonly", "yes"
                    );

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
        registry.add("spring.data.redis.password",
                () -> "test-password");

        registry.add("jwt.secret",
                () -> "test-jwt-secret-that-is-long-enough-for-hs256");
        registry.add("spring.task.scheduling.enabled", () -> false);
        registry.add("spring.sql.init.mode", () -> "never");
        registry.add("queue.scheduler.enabled", () -> false);
    }
}
