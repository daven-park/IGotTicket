package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.point.config.PointsTimeConfig;
import com.ticketing.backend.domain.point.service.PointsService;
import com.ticketing.backend.domain.practice.config.PracticeQueryTimeConfig;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeService;
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;
import org.springframework.boot.jdbc.test.autoconfigure.AutoConfigureTestDatabase;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.postgresql.PostgreSQLContainer;
import java.util.UUID;

@DataJpaTest(properties = {"spring.jpa.hibernate.ddl-auto=validate", "spring.jpa.show-sql=false"})
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import({PracticeService.class, PracticeQueryService.class, PracticeQueryTimeConfig.class,
        PointsService.class, PointsTimeConfig.class})
abstract class PracticePostgresTestSupport {
    // 같은 게임 slice들이 PostgreSQL과 Spring context를 공유해 컨테이너 수를 제한한다.
    static final PostgreSQLContainer postgres = new PostgreSQLContainer("postgres:16")
            .withDatabaseName("practice_test").withUsername("practice_test")
            .withPassword(UUID.randomUUID().toString());
    static { postgres.start(); }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
