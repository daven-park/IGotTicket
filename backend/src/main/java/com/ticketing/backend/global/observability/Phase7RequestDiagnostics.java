package com.ticketing.backend.global.observability;

import io.lettuce.core.RedisCommandTimeoutException;
import org.springframework.dao.QueryTimeoutException;
import java.sql.SQLTimeoutException;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;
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

    public enum Source { JWT_REVOCATION, CONTROLLER }
    public enum Code { REDIS_TIMEOUT, REDIS_UNAVAILABLE, DB_TIMEOUT, DATASTORE_TIMEOUT, UNKNOWN }

    /** Bounded identity walk; messages, SQL and Redis keys never participate. */
    public static Code classify(Source source, Throwable error) {
        Set<Throwable> seen = Collections.newSetFromMap(new IdentityHashMap<>());
        boolean timeout = false;
        Code typed = null;
        Throwable current = error;
        for (int depth = 0; current != null && depth < 32; depth++) {
            if (!seen.add(current)) return Code.UNKNOWN;
            if (current instanceof RedisCommandTimeoutException) {
                if (typed == Code.DB_TIMEOUT) return Code.UNKNOWN;
                typed = Code.REDIS_TIMEOUT;
            }
            if (current instanceof SQLTimeoutException) {
                if (typed == Code.REDIS_TIMEOUT) return Code.UNKNOWN;
                typed = Code.DB_TIMEOUT;
            }
            timeout |= current instanceof QueryTimeoutException;
            current = current.getCause();
        }
        if (current != null) return Code.UNKNOWN;
        if (source == Source.JWT_REVOCATION) {
            if (typed == Code.DB_TIMEOUT) return Code.UNKNOWN;
            return typed == Code.REDIS_TIMEOUT || timeout ? Code.REDIS_TIMEOUT : Code.REDIS_UNAVAILABLE;
        }
        return typed != null ? typed : timeout ? Code.DATASTORE_TIMEOUT : Code.UNKNOWN;
    }

    public static Code failure(Source source, Throwable error) {
        Code code = classify(source, error);
        String requestId = REQUEST_ID.get();
        if (requestId != null) {
            LOG.info("phase7_request event=FAILURE request_id={} source={} code={} status=503",
                    requestId, source, code);
        }
        return code;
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
