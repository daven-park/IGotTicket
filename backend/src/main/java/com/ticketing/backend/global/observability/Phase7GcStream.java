package com.ticketing.backend.global.observability;

import jdk.jfr.FlightRecorder;
import jdk.jfr.consumer.RecordingStream;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Map;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;

/** Dedicated, selected-event disk stream. Repository ownership is supplied by the VM controller. */
public final class Phase7GcStream implements AutoCloseable {
    static final Set<String> EVENTS = Set.of("jdk.GCPhasePause", "jdk.GarbageCollection", "jdk.DataLoss");
    private final Phase7NumericBuffer buffer;
    private final Path repository;
    private RecordingStream stream;
    private volatile boolean closing;
    private final AtomicLong lastFlush = new AtomicLong();
    private long recordingId;

    public Phase7GcStream(Phase7NumericBuffer buffer, Path repository) {
        this.buffer = buffer;
        this.repository = repository.toAbsolutePath().normalize();
    }

    public boolean start() {
        try {
            if (!FlightRecorder.isAvailable()) { buffer.fail(Phase7NumericBuffer.Failure.JFR_UNAVAILABLE); return false; }
            if (!FlightRecorder.getFlightRecorder().getRecordings().isEmpty()) {
                buffer.fail(Phase7NumericBuffer.Failure.JFR_SHARED); return false;
            }
            // Logical retention alone does not bound physical chunks. Require the reviewed chunk cap.
            if (!repositoryOptions(ManagementFactory.getRuntimeMXBean().getInputArguments(), repository)
                    || !Files.isDirectory(repository, LinkOption.NOFOLLOW_LINKS)
                    || Files.isSymbolicLink(repository)) {
                buffer.fail(Phase7NumericBuffer.Failure.REPOSITORY); return false;
            }
            try (var entries = Files.list(repository)) {
                if (entries.findAny().isPresent()) { buffer.fail(Phase7NumericBuffer.Failure.REPOSITORY); return false; }
            }
            var available = FlightRecorder.getFlightRecorder().getEventTypes().stream()
                    .map(jdk.jfr.EventType::getName).collect(java.util.stream.Collectors.toSet());
            if (!available.containsAll(EVENTS)) { buffer.fail(Phase7NumericBuffer.Failure.JFR_UNAVAILABLE); return false; }
            stream = new RecordingStream();
            stream.setMaxAge(Duration.ofSeconds(60));
            stream.setMaxSize(8 * 1024 * 1024);
            stream.setOrdered(true);
            for (String name : EVENTS) stream.enable(name).withoutStackTrace().withThreshold(Duration.ZERO);
            stream.onEvent("jdk.GCPhasePause", event -> buffer.offer("gc_pause", Map.of(
                    "gc_id", event.getLong("gcId"), "start_epoch_ns", epoch(event.getStartTime()),
                    "end_epoch_ns", epoch(event.getEndTime()), "duration_ns", event.getDuration().toNanos())));
            stream.onEvent("jdk.GarbageCollection", event -> buffer.offer("gc_cycle", Map.of(
                    "gc_id", event.getLong("gcId"), "start_epoch_ns", epoch(event.getStartTime()),
                    "end_epoch_ns", epoch(event.getEndTime()), "duration_ns", event.getDuration().toNanos())));
            stream.onEvent("jdk.DataLoss", event -> {
                buffer.offer("jfr_data_loss", Map.of("amount_bytes", event.getLong("amount"), "total_bytes", event.getLong("total")));
                buffer.fail(Phase7NumericBuffer.Failure.JFR_DATA_LOSS);
            });
            stream.onFlush(() -> lastFlush.set(System.currentTimeMillis()));
            stream.onError(error -> buffer.fail(Phase7NumericBuffer.Failure.JFR_STREAM));
            stream.onClose(() -> { if (!closing) buffer.fail(Phase7NumericBuffer.Failure.JFR_CLOSED); });
            recordingId = FlightRecorder.getFlightRecorder().getRecordings().getFirst().getId();
            stream.startAsync();
            return true;
        } catch (RuntimeException | java.io.IOException error) {
            buffer.fail(Phase7NumericBuffer.Failure.JFR_STREAM);
            close();
            return false;
        }
    }

    static boolean repositoryOptions(List<String> arguments, Path repository) {
        String expected = "-XX:FlightRecorderOptions=repository=" + repository + ",maxchunksize=1m";
        long count = arguments.stream().filter(a -> a.startsWith("-XX:FlightRecorderOptions")).count();
        return count == 1 && arguments.contains(expected)
                && arguments.stream().noneMatch(a -> a.startsWith("-XX:StartFlightRecording"));
    }

    static long epoch(java.time.Instant instant) {
        return Math.addExact(Math.multiplyExact(instant.getEpochSecond(), 1_000_000_000L), instant.getNano());
    }

    public long lastFlushEpochMs() { return lastFlush.get(); }

    public long repositoryBytes() {
        try {
            if (FlightRecorder.getFlightRecorder().getRecordings().stream().anyMatch(r -> r.getId() != recordingId)) {
                buffer.fail(Phase7NumericBuffer.Failure.JFR_SHARED);
                close();
            }
            long bytes = 0;
            try (var paths = Files.walk(repository)) {
                for (Path path : paths.toList()) {
                    if (Files.isSymbolicLink(path)) throw new java.io.IOException();
                    if (Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) bytes = Math.addExact(bytes, Files.size(path));
                }
            }
            if (bytes > 16 * 1024 * 1024) { buffer.fail(Phase7NumericBuffer.Failure.REPOSITORY); close(); }
            return bytes;
        } catch (RuntimeException | java.io.IOException error) {
            buffer.fail(Phase7NumericBuffer.Failure.REPOSITORY); close(); return 0;
        }
    }

    @Override public void close() {
        closing = true;
        if (stream != null) stream.close();
    }
}
