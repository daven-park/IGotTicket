package com.ticketing.backend.domain.auth.service;

import com.ticketing.backend.domain.auth.config.AuthLoginProperties;
import com.ticketing.backend.global.exception.LoginOverloadedException;
import org.springframework.stereotype.Component;

import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

@Component
public class LoginConcurrencyLimiter {

    private final Semaphore permits;
    private final long retryAfterSeconds;

    public LoginConcurrencyLimiter(AuthLoginProperties properties) {
        this.permits = new Semaphore(properties.maxConcurrent(), true);
        this.retryAfterSeconds = properties.retryAfterSeconds();
    }

    public <T> T execute(Supplier<T> loginAction) {
        if (!permits.tryAcquire()) {
            throw new LoginOverloadedException(retryAfterSeconds);
        }

        try {
            return loginAction.get();
        } finally {
            permits.release();
        }
    }
}
