package com.ticketing.backend.domain.real.repository;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.postgresql.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DisplayName("UIR-ROUND-01")
class RealPublicMigrationTest {

    @Test
    @DisplayName("UIR-ROUND-01 migrates V9 rooms to PERSONAL and enforces public ownership and personal uniqueness")
    void migratesPersonalAndPublicConstraints() {
        try (var postgres = new PostgreSQLContainer("postgres:16").withUrlParam("sslmode", "disable")) {
            postgres.start();
            var source = new DriverManagerDataSource(postgres.getJdbcUrl(), postgres.getUsername(),
                    postgres.getPassword());
            var db = new JdbcTemplate(source);
            Flyway.configure().dataSource(source).target("9").load().migrate();
            db.update("""
                    INSERT INTO real_rooms
                        (user_id, concert_id, template_id, seat_count, bot_count, wait_minutes, seed,
                         target_round, target_zone, fallback_zone, open_at, expires_at, created_at, status)
                    VALUES (1, 1, 'last-train', 300, 1000, 1, 1, 1, 'A', 'B', now(), now(), now(), 'WAITING')
                    """);
            Flyway.configure().dataSource(source).load().migrate();
            assertThat(db.queryForObject("SELECT mode FROM real_rooms", String.class)).isEqualTo("PERSONAL");
            String insert = """
                    INSERT INTO real_rooms
                        (user_id, concert_id, template_id, seat_count, bot_count, wait_minutes, seed,
                         target_round, target_zone, fallback_zone, open_at, expires_at, created_at, status, mode, slot_start)
                    VALUES (?, 2, 'last-train', ?, ?, ?, 1, 1, 'A', 'B', now(), now(), now(), 'WAITING', ?, %s)
                    """;
            assertThatThrownBy(() -> db.update(insert.formatted("NULL"), 1, 300, 1000, 1, "PERSONAL"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> db.update(insert.formatted("now()"), 1, 500, 0, 30, "PUBLIC"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> db.update(insert.formatted("NULL"), null, 300, 1000, 1, "PERSONAL"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThat(db.update(insert.formatted("now()"), null, 500, 0, 30, "PUBLIC")).isEqualTo(1);
        }
    }
}
