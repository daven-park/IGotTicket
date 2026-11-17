package com.ticketing.backend.global.observability;

import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

/** One diagnostic scheduler; callbacks only aggregate or enqueue numeric records. */
public final class Phase7NumericMonitor implements AutoCloseable {
    private final Phase7NumericBuffer buffer = new Phase7NumericBuffer(8192);
    private final Phase7GcStream gc;
    private final Phase7RedisLatency redis = new Phase7RedisLatency(buffer);
    private final Consumer<String> output;
    private ScheduledExecutorService scheduler;
    private long heartbeat;
    private static final long MONOTONIC_ORIGIN = System.nanoTime();

    public Phase7NumericMonitor(Path repository, Consumer<String> output) {
        this.gc = new Phase7GcStream(buffer, repository);
        this.output = output;
    }

    public Phase7RedisLatency redis() { return redis; }

    public void start() {
        gc.start();
        scheduler = Executors.newSingleThreadScheduledExecutor(task -> {
            var thread = new Thread(task, "phase7-numeric-monitor"); thread.setDaemon(true); return thread;
        });
        scheduler.scheduleWithFixedDelay(this::tick, 0, 1, TimeUnit.SECONDS);
    }

    void tick() {
        try {
            redis.tick();
            long bytes = gc.repositoryBytes();
            buffer.offer("heartbeat", heartbeatFields(++heartbeat, buffer.failure().name(), gc.lastFlushEpochMs(), bytes, redis.loopCount(), buffer.size()));
            int bytesWritten = 0;
            for (var row : buffer.drain(128)) {
                String text = json(row);
                bytesWritten += text.length() + 1;
                if (bytesWritten > 64 * 1024) { buffer.fail(Phase7NumericBuffer.Failure.OUTPUT); break; }
                output.accept(text);
            }
        } catch (RuntimeException error) { buffer.fail(Phase7NumericBuffer.Failure.OUTPUT); }
    }

    static Map<String, Object> heartbeatFields(long heartbeat, String failure, long flush, long bytes, int loops, int queued) {
        long jvmStart = java.lang.management.ManagementFactory.getRuntimeMXBean().getStartTime();
        long before = System.nanoTime() - MONOTONIC_ORIGIN;
        long wall = System.currentTimeMillis();
        long after = System.nanoTime() - MONOTONIC_ORIGIN;
        var fields = new java.util.LinkedHashMap<String, Object>();
        fields.put("heartbeat", heartbeat); fields.put("failure", failure);
        fields.put("jfr_flush_epoch_ms", flush); fields.put("repository_bytes", bytes);
        fields.put("loop_count", loops); fields.put("queued_records", queued);
        fields.put("jvm_start_epoch_ms", jvmStart); fields.put("clock_epoch_ms", wall);
        fields.put("clock_before_ns", before); fields.put("clock_after_ns", after);
        return fields;
    }

    // Producers supply only fixed enums/keys and numbers. No JSON conversion of event/exception objects.
    static String json(Map<String, Object> row) {
        var result = new StringBuilder("{");
        for (var entry : row.entrySet()) {
            if (result.length() > 1) result.append(',');
            result.append('"').append(entry.getKey()).append("\":");
            if (entry.getValue() instanceof String value) result.append('"').append(value).append('"');
            else if (entry.getValue() instanceof Long || entry.getValue() instanceof Integer) result.append(entry.getValue());
            else throw new IllegalArgumentException("numeric_type");
        }
        return result.append('}').toString();
    }

    @Override public void close() {
        if (scheduler != null) {
            scheduler.shutdownNow();
            try { scheduler.awaitTermination(5, TimeUnit.SECONDS); }
            catch (InterruptedException error) { Thread.currentThread().interrupt(); }
        }
        redis.close(); gc.close();
    }
}
