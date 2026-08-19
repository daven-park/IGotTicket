package com.ticketing.backend.domain.auth.service;

import com.ticketing.backend.domain.auth.config.AuthLoginProperties;
import com.ticketing.backend.global.exception.LoginOverloadedException;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LoginConcurrencyLimiterTest {

    @Test
    void rejectsImmediatelyWhenAllLoginPermitsAreInUse() throws Exception {
        LoginConcurrencyLimiter limiter = new LoginConcurrencyLimiter(new AuthLoginProperties(1, 1));
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        AtomicReference<Throwable> firstLoginError = new AtomicReference<>();

        Thread firstLogin = new Thread(() -> {
            try {
                limiter.execute(() -> {
                    started.countDown();
                    await(release);
                    return null;
                });
            } catch (Throwable error) {
                firstLoginError.set(error);
            }
        });
        firstLogin.start();
        assertTrue(started.await(1, TimeUnit.SECONDS));

        assertThrows(LoginOverloadedException.class, () -> limiter.execute(() -> null));

        release.countDown();
        firstLogin.join(1000);
        assertTrue(!firstLogin.isAlive());
        assertDoesNotThrow(() -> {
            if (firstLoginError.get() != null) {
                throw firstLoginError.get();
            }
        });
        assertDoesNotThrow(() -> limiter.execute(() -> null));
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while simulating a login request", e);
        }
    }
}
