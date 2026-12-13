package com.ticketing.backend.global.config;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DisplayName("UIR-PT-04")
class PracticePointsBridgeFilterTest {
    @Test
    @DisplayName("rejects an invalid bridge credential configuration")
    void rejectsInvalidCredentialConfiguration() {
        assertThatThrownBy(() -> new PracticePointsBridgeFilter("short"))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("Invalid service credential configuration");
    }
}
