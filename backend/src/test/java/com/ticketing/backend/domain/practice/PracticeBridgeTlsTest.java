package com.ticketing.backend.domain.practice;

import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.net.URI;
import java.net.http.*;
import java.nio.file.*;
import java.security.KeyStore;
import java.time.Duration;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class PracticeBridgeTlsTest extends IntegrationTestSupport {
    private static final String secret = UUID.randomUUID().toString();
    private static final String password = UUID.randomUUID().toString();
    private static Path store;

    @DynamicPropertySource
    static void configureTls(DynamicPropertyRegistry properties) throws Exception {
        Path dir = Files.createTempDirectory("practice-tls");
        store = dir.resolve("fixture.p12");
        dir.toFile().deleteOnExit();
        store.toFile().deleteOnExit();
        var keytool = Path.of(System.getProperty("java.home"), "bin", "keytool");
        var process = new ProcessBuilder(keytool.toString(), "-genkeypair", "-alias", "fixture", "-keyalg", "RSA",
                "-dname", "CN=localhost", "-ext", "SAN=dns:localhost", "-validity", "1",
                "-keystore", store.toString(), "-storepass", password)
                .redirectErrorStream(true).redirectOutput(ProcessBuilder.Redirect.DISCARD).start();
        if (process.waitFor() != 0) throw new IllegalStateException("Synthetic certificate unavailable");
        properties.add("practice.bridge.enabled", () -> true);
        properties.add("practice.bridge.secret", () -> secret);
        properties.add("server.ssl.enabled", () -> true);
        properties.add("server.ssl.key-store", () -> store.toUri().toString());
        properties.add("server.ssl.key-store-password", () -> password);
    }

    @LocalServerPort int port;
    @Autowired JwtUtil jwt;

    @Test void GAME04_realTlsRequiresGameServiceAndValidCaller() throws Exception {
        var trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        trust.init(KeyStore.getInstance(store.toFile(), password.toCharArray()));
        var tls = SSLContext.getInstance("TLS");
        tls.init(null, trust.getTrustManagers(), null);
        var client = HttpClient.newBuilder().sslContext(tls).connectTimeout(Duration.ofSeconds(3)).build();
        var request = HttpRequest.newBuilder(URI.create("https://localhost:" + port + "/internal/practice/identity"))
                .timeout(Duration.ofSeconds(5)).POST(HttpRequest.BodyPublishers.noBody())
                .header("Authorization", "Bearer " + jwt.createAccessToken(19L, "fixture@example.test", "USER"));
        assertThat(client.send(request.build(), HttpResponse.BodyHandlers.discarding()).statusCode()).isEqualTo(403);
        var response = client.send(request.header("X-Practice-Service", secret).build(), HttpResponse.BodyHandlers.ofString());
        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.body()).isEqualTo("19");
    }
}
