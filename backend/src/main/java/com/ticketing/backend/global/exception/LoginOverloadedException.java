package com.ticketing.backend.global.exception;

public class LoginOverloadedException extends RuntimeException {

    private final long retryAfterSeconds;

    public LoginOverloadedException(long retryAfterSeconds) {
        super("로그인 요청이 많습니다. 잠시 후 다시 시도해주세요.");
        this.retryAfterSeconds = retryAfterSeconds;
    }

    public long retryAfterSeconds() {
        return retryAfterSeconds;
    }
}
