package com.ticketing.backend.global.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/** Diagnostic nonce is not a session ID. Only fixed events may reach this logger. */
public final class Phase7RequestDiagnostics {
    private static final Logger LOG = LoggerFactory.getLogger(Phase7RequestDiagnostics.class);
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    public enum Event {
        CREATED, REUSED, MISSING_RESULT, UNEXPECTED_RESULT, CORRUPT_INDEX,
        SESSION_UNAVAILABLE, SESSION_INVALID, SESSION_EXPIRED, WAITING_MEMBER_MISSING,
        STATUS_SNAPSHOT_MISSING, RETRY_EXHAUSTED
    }

    private Phase7RequestDiagnostics() {}

    static void begin(String requestId) {
        REQUEST_ID.set(requestId);
        LOG.info("phase7_request event=BEGIN request_id={} epoch_ms={}", requestId, System.currentTimeMillis());
    }

    public static void record(Event event, int attempt) {
        String requestId = REQUEST_ID.get();
        if (requestId != null) {
            LOG.info("phase7_request event={} request_id={} attempt={}", event, requestId, attempt);
        }
    }

    static void end(int status, long elapsedNanos, boolean returned) {
        LOG.info("phase7_request event=END request_id={} status={} elapsed_us={} completion={}",
                REQUEST_ID.get(), status, Math.max(0, elapsedNanos / 1_000), returned ? "RETURNED" : "THREW");
    }

    static void clear() {
        REQUEST_ID.remove();
    }
}
