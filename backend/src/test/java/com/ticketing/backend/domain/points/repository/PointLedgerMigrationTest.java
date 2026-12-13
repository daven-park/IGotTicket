package com.ticketing.backend.domain.points.repository;

import com.ticketing.backend.domain.points.PointsTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DisplayName("UIR-PT-01")
class PointLedgerMigrationTest extends PointsTestSupport {

    @Test
    @DisplayName("UIR-PT-01 enforces positive amounts, valid sources, user references and unique source keys")
    void enforcesLedgerConstraints() {
        long owner = createUser("ledger@example.test");
        long other = createUser("other@example.test");
        insertGrant(owner, 10, "CHALLENGE", "challenge:1", MIDNIGHT);
        insertGrant(owner, 50, "REAL_PERSONAL", "real:1:" + owner, MIDNIGHT);
        insertGrant(other, 10, "REAL_PUBLIC_JOIN", "round:2:" + other + ":join", MIDNIGHT);
        insertGrant(other, 100, "REAL_PUBLIC_SUCCESS", "round:2:" + other + ":success", MIDNIGHT);
        assertThatThrownBy(() -> insertGrant(owner, 0, "CHALLENGE", "zero", MIDNIGHT))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThatThrownBy(() -> insertGrant(owner, -1, "CHALLENGE", "negative", MIDNIGHT))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThatThrownBy(() -> insertGrant(owner, 1, "OTHER", "unknown-source", MIDNIGHT))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThatThrownBy(() -> insertGrant(-1, 1, "CHALLENGE", "unknown-user", MIDNIGHT))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThatThrownBy(() -> insertGrant(other, 1, "CHALLENGE", "challenge:1", MIDNIGHT))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThat(amounts(owner)).containsExactly(10, 50);
        assertThat(amounts(other)).containsExactly(10, 100);
    }
}
