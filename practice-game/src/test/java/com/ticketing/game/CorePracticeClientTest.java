package com.ticketing.game;

import org.junit.jupiter.api.Test;
import java.net.URI;
import java.util.UUID;
import static org.assertj.core.api.Assertions.*;

class CorePracticeClientTest {
    private final String secret = UUID.randomUUID().toString();

    @Test void GAME04_rejectsUnsafeDestinationsOrWeakCredential() {
        for (String value : new String[]{"http://core", "https:///path", "https://user@core", "https://core/path",
                "https://core?q=1", "https://core#fragment"}) {
            assertThatThrownBy(() -> new CorePracticeClient(URI.create(value), secret))
                    .isInstanceOf(IllegalArgumentException.class);
        }
        assertThatThrownBy(() -> new CorePracticeClient(URI.create("https://core"), "short"))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test void GAME03_rejectsOversizedAndWrongSchemeBeforeContactingCore() {
        var client = new CorePracticeClient(URI.create("https://localhost"), secret);
        for (String header : new String[]{"Bearer " + "x".repeat(8192), "Basic x", "Bearer token token"}) {
            assertThatThrownBy(() -> client.identify(header)).isInstanceOf(CorePracticeClient.CallerRejected.class);
        }
    }
}
