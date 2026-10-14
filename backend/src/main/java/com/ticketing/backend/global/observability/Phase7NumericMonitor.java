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
            buffer.offer("heartbeat", Map.of("heartbeat", ++heartbeat, "failure", buffer.failure().name(),
                    "jfr_flush_epoch_ms", gc.lastFlushEpochMs(), "repository_bytes", bytes,
                    "loop_count", redis.loopCount(), "queued_records", buffer.size()));
            int bytesWritten = 0;
            for (var row : buffer.drain(128)) {
                String text = json(row);
                bytesWritten += text.length() + 1;
                if (bytesWritten > 64 * 1024) { buffer.fail(Phase7NumericBuffer.Failure.OUTPUT); break; }
                output.accept(text);
            }
        } catch (RuntimeException error) { buffer.fail(Phase7NumericBuffer.Failure.OUTPUT); }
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
