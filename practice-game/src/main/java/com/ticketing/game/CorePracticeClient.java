package com.ticketing.game;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.practice.service.RankingNames;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.net.ssl.HttpsURLConnection;
import java.io.IOException;
import java.net.Proxy;
import java.net.URI;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Component
class CorePracticeClient implements RankingNames {
    private static final String IDENTITY_PATH = "/internal/practice/identity";
    private static final String SETTLEMENT_PATH = "/internal/practice/challenge-grants";
    private static final int MAX_RESPONSE = 32768;
    private final URI origin;
    private final String secret;
    private final ObjectMapper json = new ObjectMapper();

    CorePracticeClient(@Value("${practice.core.origin}") URI origin, @Value("${practice.bridge.secret}") String secret) {
        if (!"https".equals(origin.getScheme()) || origin.getHost() == null || origin.getUserInfo() != null
                || !origin.getPath().isEmpty() || origin.getRawQuery() != null || origin.getFragment() != null) {
            throw new IllegalArgumentException("Invalid private core origin");
        }
        if (!secret.matches("[A-Za-z0-9_-]{32,128}")) throw new IllegalArgumentException("Invalid service credential configuration");
        this.origin = origin;
        this.secret = secret;
    }

    long identify(String authorization) {
        if (authorization == null || authorization.length() > 8192 || !authorization.matches("Bearer [A-Za-z0-9._-]+")) {
            throw new CallerRejected();
        }
        var value = post(IDENTITY_PATH, Map.of("Authorization", authorization), null);
        if (!value.isIntegralNumber() || !value.canConvertToLong() || value.longValue() <= 0) throw new BridgeUnavailable();
        return value.longValue();
    }

    @Override
    public Map<Long, String> publicNames(List<Long> ids) {
        String batch = ids.stream().map(String::valueOf).collect(Collectors.joining(","));
        var reply = post("/internal/practice/names", Map.of("X-Practice-Ids", batch), null);
        if (!reply.isObject()) throw new BridgeUnavailable();
        Map<Long, String> names = new HashMap<>();
        for (var field : reply.properties()) {
            long id;
            try {
                id = Long.parseLong(field.getKey());
            } catch (NumberFormatException invalid) {
                throw new BridgeUnavailable();
            }
            var name = field.getValue();
            if (!ids.contains(id) || !name.isTextual() || !RankingNames.accepts(name.textValue())) throw new BridgeUnavailable();
            names.put(id, name.textValue());
        }
        return names;
    }

    int grantChallenge(long userId, long resultId, int reachedRound, String submissionId) {
        var reply = post(SETTLEMENT_PATH, Map.of(), new ChallengeGrant(userId, resultId, reachedRound, submissionId));
        var granted = reply.path("pointsGranted");
        if (!granted.isIntegralNumber() || !granted.canConvertToInt() || granted.intValue() < 0) {
            throw new BridgeUnavailable();
        }
        return granted.intValue();
    }

    private JsonNode post(String path, Map<String, String> headers, Object body) {
        HttpsURLConnection connection = null;
        try {
            connection = (HttpsURLConnection) origin.resolve(path).toURL().openConnection(Proxy.NO_PROXY);
            connection.setConnectTimeout(1500);
            connection.setReadTimeout(2000);
            connection.setInstanceFollowRedirects(false);
            connection.setUseCaches(false);
            connection.setRequestMethod("POST");
            connection.setRequestProperty("X-Practice-Service", secret);
            headers.forEach(connection::setRequestProperty);
            if (body != null) {
                byte[] bytes = json.writeValueAsBytes(body);
                connection.setRequestProperty("Content-Type", "application/json");
                connection.setDoOutput(true);
                connection.setFixedLengthStreamingMode(bytes.length);
                try (var stream = connection.getOutputStream()) {
                    stream.write(bytes);
                }
            }
            int status = connection.getResponseCode();
            if (status == 401 && path.equals(IDENTITY_PATH)) throw new CallerRejected();
            if (path.equals(SETTLEMENT_PATH) && (status == 400 || status == 409)) throw new GrantRejected();
            if (status != 200) throw new BridgeUnavailable();
            try (var stream = connection.getInputStream()) {
                byte[] bytes = stream.readNBytes(MAX_RESPONSE + 1);
                if (bytes.length > MAX_RESPONSE) throw new BridgeUnavailable();
                return json.reader().with(com.fasterxml.jackson.databind.DeserializationFeature.FAIL_ON_TRAILING_TOKENS).readTree(bytes);
            }
        } catch (IOException failure) {
            throw new BridgeUnavailable();
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    private record ChallengeGrant(long userId, long resultId, int reachedRound, String submissionId) {}

    static final class CallerRejected extends RuntimeException {}
    static final class BridgeUnavailable extends RuntimeException {}
    static final class GrantRejected extends RuntimeException {}
}
