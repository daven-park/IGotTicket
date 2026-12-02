package com.ticketing.backend.domain.practicebridge;

import com.ticketing.backend.domain.practice.service.RankingNames;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Map;

@RestController
@RequestMapping("/internal/practice")
@ConditionalOnProperty(name = "practice.bridge.enabled", havingValue = "true")
public class PracticeBridge {
    private final byte[] secret;
    private final UserRepository users;

    public PracticeBridge(@Value("${practice.bridge.secret}") String secret, UserRepository users) {
        if (!secret.matches("[A-Za-z0-9_-]{32,128}")) throw new IllegalArgumentException("Invalid service credential configuration");
        this.secret = secret.getBytes(StandardCharsets.US_ASCII);
        this.users = users;
    }

    private void authenticate(HttpServletRequest request) {
        String supplied = request.getHeader("X-Practice-Service");
        if (!request.isSecure() || request.getAttribute("jakarta.servlet.request.ssl_session_id") == null
                || supplied == null || !MessageDigest.isEqual(secret, supplied.getBytes(StandardCharsets.UTF_8))) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
    }

    @PostMapping("/identity")
    public Long identity(HttpServletRequest request, @AuthenticationPrincipal AuthenticatedUser caller) {
        authenticate(request);
        if (caller == null || caller.getId() == null || caller.getId() <= 0) throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        return caller.getId();
    }

    @PostMapping("/names")
    public Map<Long, String> names(HttpServletRequest request) {
        authenticate(request);
        String input = request.getHeader("X-Practice-Ids");
        if (input == null || input.length() > 999 || !input.matches("[1-9][0-9]{0,18}(,[1-9][0-9]{0,18}){0,49}")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        try {
            var names = new java.util.HashMap<>(users.publicNames(Arrays.stream(input.split(",")).map(Long::valueOf).toList()));
            names.values().removeIf(name -> !RankingNames.accepts(name));
            return names;
        } catch (NumberFormatException invalid) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Void> rejected(ResponseStatusException failure) {
        return ResponseEntity.status(failure.getStatusCode()).build();
    }
}
