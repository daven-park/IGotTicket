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
        try {
            assertTrue(started.await(5, TimeUnit.SECONDS));
            assertThrows(LoginOverloadedException.class, () -> limiter.execute(() -> null));
        } finally {
            release.countDown();
            firstLogin.join(5000);
            if (firstLogin.isAlive()) {
                firstLogin.interrupt();
                firstLogin.join(5000);
            }
        }
        assertTrue(!firstLogin.isAlive());
        assertDoesNotThrow(() -> {
            if (firstLoginError.get() != null) {
                throw firstLoginError.get();
            }
        });
        assertDoesNotThrow(() -> limiter.execute(() -> null));
    }

    @Test
    void releasesPermitWhenLoginActionThrows() {
        LoginConcurrencyLimiter limiter = new LoginConcurrencyLimiter(new AuthLoginProperties(1, 3));
        IllegalStateException failure = new IllegalStateException("test login failure");
        org.junit.jupiter.api.Assertions.assertSame(failure,
                assertThrows(IllegalStateException.class, () -> limiter.execute(() -> { throw failure; })));
        org.junit.jupiter.api.Assertions.assertEquals("recovered", limiter.execute(() -> "recovered"));
    }

    @Test
    void overloadCarriesConfiguredRetryDelay() {
        LoginConcurrencyLimiter limiter = new LoginConcurrencyLimiter(new AuthLoginProperties(1, 3));
        limiter.execute(() -> {
            LoginOverloadedException error = assertThrows(LoginOverloadedException.class,
                    () -> limiter.execute(() -> null));
            org.junit.jupiter.api.Assertions.assertEquals(3L, error.retryAfterSeconds());
            return null;
        });
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Login test release timed out");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while simulating a login request", e);
        }
    }
}
