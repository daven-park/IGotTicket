package com.ticketing.backend.domain.points.repository;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.postgresql.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DisplayName("UIR-BET-02")
class RealBetMigrationTest {

    @Test
    @DisplayName("UIR-BET-02 preserves V11 grants and enforces signed sources and unique bets in V12")
    void migratesAndEnforcesConstraints() {
        try (var postgres = new PostgreSQLContainer("postgres:16").withUrlParam("sslmode", "disable")) {
            postgres.start();
            var source = new DriverManagerDataSource(postgres.getJdbcUrl(), postgres.getUsername(),
                    postgres.getPassword());
            var db = new JdbcTemplate(source);
            Flyway.configure().dataSource(source).target("11").load().migrate();
            String ledger = """
                    INSERT INTO point_ledger (user_id, amount, source_type, source_key, created_at)
                    VALUES (1, ?, ?, ?, now())
                    """;
            db.update(ledger, 100, "CHALLENGE", "old");
            db.update("""
                    INSERT INTO real_rooms
                        (user_id, concert_id, template_id, seat_count, bot_count, wait_minutes, seed,
                         target_round, target_zone, fallback_zone, open_at, expires_at, created_at, status)
                    VALUES (1, 1, 'last-train', 300, 1000, 1, 1, 1, 'A', 'B', now(), now(), now(), 'WAITING')
                    """);
            Flyway.configure().dataSource(source).load().migrate();
            db.update(ledger, -11, "BET_STAKE", "stake");
            db.update(ledger, 16, "BET_WIN", "win");
            assertThat(db.queryForObject("SELECT SUM(amount) FROM point_ledger", Long.class)).isEqualTo(105);
            assertThatThrownBy(() -> db.update(ledger, 10, "BET_WIN", "old"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            for (String type : java.util.List.of("CHALLENGE", "REAL_PERSONAL", "REAL_PUBLIC_JOIN",
                    "REAL_PUBLIC_SUCCESS", "BET_WIN")) {
                assertThatThrownBy(() -> db.update(ledger, -10, type, "invalid"))
                        .isInstanceOf(DataIntegrityViolationException.class);
                assertThatThrownBy(() -> db.update(ledger, 0, type, "invalid"))
                        .isInstanceOf(DataIntegrityViolationException.class);
            }
            assertThatThrownBy(() -> db.update(ledger, 10, "BET_STAKE", "invalid"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> db.update(ledger, 0, "BET_STAKE", "invalid"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> db.update(ledger, 1, "OTHER", "invalid"))
                    .isInstanceOf(DataIntegrityViolationException.class);

            String bet = """
                    INSERT INTO real_bets
                        (user_id, room_id, target, stake, multiplier, status, created_at)
                    VALUES (1, 1, 'SEAT', ?, ?, ?, now())
                    """;
            assertThatThrownBy(() -> db.update(bet, 10, 2, "PLACED"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> db.update(bet, 9, 1.5, "PLACED"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThatThrownBy(() -> db.update(bet, 10, 1.5, "WON"))
                    .isInstanceOf(DataIntegrityViolationException.class);
            assertThat(db.update(bet, 10, 1.5, "PLACED")).isEqualTo(1);
            assertThatThrownBy(() -> db.update(bet, 10, 1.5, "PLACED"))
                    .isInstanceOf(DataIntegrityViolationException.class);
        }
    }
}
