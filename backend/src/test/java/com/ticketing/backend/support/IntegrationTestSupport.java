package com.ticketing.backend.support;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.webmvc.test.autoconfigure.MockMvcPrint;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@AutoConfigureMockMvc(print = MockMvcPrint.NONE)
public abstract class IntegrationTestSupport {

    static final PostgreSQLContainer postgres =
            // 개발 VM docker-compose와 동일한 PostgreSQL 메이저 버전
            new PostgreSQLContainer("postgres:16")
                    .withDatabaseName("ticketing")
                    .withUsername("ticketing")
                    .withPassword("ticketing");
    static final GenericContainer<?> redis =
            // 개발 VM docker-compose와 동일한 Redis 메이저 버전·비밀번호 인증 방식
            new GenericContainer<>(DockerImageName.parse("redis:7"))
                    .withExposedPorts(6379)
                    .withCommand(
                            "redis-server",
                            "--requirepass", "test-password",
                            "--appendonly", "yes"
                    );

    static {
        postgres.start();
        redis.start();
    }

    @Autowired
    private StringRedisTemplate redisTemplate;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        // Cached Spring contexts each hold a pool against the same PostgreSQL container.
        registry.add("spring.datasource.hikari.maximum-pool-size", () -> 4);
        registry.add("spring.datasource.hikari.minimum-idle", () -> 1);

        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
        registry.add("spring.data.redis.password",
                () -> "test-password");

        registry.add("jwt.secret",
                () -> "test-jwt-secret-that-is-long-enough-for-hs256");
        registry.add("spring.task.scheduling.enabled", () -> false);
        registry.add("queue.scheduler.enabled", () -> false);
    }

    @BeforeEach
    @AfterEach
    protected void cleanTestData() {
        redisTemplate.execute((RedisCallback<Void>) connection -> {
            connection.serverCommands().flushDb();
            return null;
        });

        // shedlock is not truncated: ShedLock caches lock rows it has created and afterwards only UPDATEs them,
        // so deleting the rows under a shared LockProvider makes later acquisitions fail. Tests use distinct names.
        jdbcTemplate.execute(
                "TRUNCATE TABLE bookings, seats, concerts, users, inquiries, external_concerts "
                        + "RESTART IDENTITY CASCADE"
        );
    }
}
