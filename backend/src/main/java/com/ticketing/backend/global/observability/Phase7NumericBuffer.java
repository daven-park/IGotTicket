package com.ticketing.backend.global.observability;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Only fixed keys/enums and numbers are accepted by producers. No event objects survive callbacks. */
public final class Phase7NumericBuffer {
    public enum Failure { NONE, OVERFLOW, INVALID_SAMPLE, JFR_UNAVAILABLE, JFR_SHARED,
        JFR_STREAM, JFR_CLOSED, JFR_DATA_LOSS, REPOSITORY, LOOP_LIMIT, LOOP_REJECTED, OUTPUT }
    private final int capacity;
    private final ArrayDeque<Map<String, Object>> queue = new ArrayDeque<>();
    private long sequence;
    private Failure failure = Failure.NONE;

    public Phase7NumericBuffer(int capacity) {
        if (capacity < 1 || capacity > 8192) throw new IllegalArgumentException("numeric_capacity");
        this.capacity = capacity;
    }

    public synchronized void fail(Failure code) {
        if (failure == Failure.NONE) failure = code;
    }

    public synchronized Failure failure() { return failure; }

    synchronized void offer(String kind, Map<String, Object> fields) {
        if (queue.size() >= capacity) { fail(Failure.OVERFLOW); return; }
        var row = new java.util.LinkedHashMap<String, Object>();
        row.put("schema_version", 2);
        row.put("kind", kind);
        row.put("seq", ++sequence);
        row.put("observed_epoch_ms", System.currentTimeMillis());
        row.putAll(fields);
        queue.add(Map.copyOf(row));
    }

    public synchronized List<Map<String, Object>> drain(int limit) {
        var rows = new ArrayList<Map<String, Object>>();
        while (!queue.isEmpty() && rows.size() < limit) rows.add(queue.removeFirst());
        return rows;
    }

    public synchronized int size() { return queue.size(); }
}
