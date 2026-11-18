package com.ticketing.backend.global.observability;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.lettuce.core.protocol.CommandType;
import io.lettuce.core.metrics.CommandLatencyRecorder;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class Phase7NumericContractTest {
    @TempDir Path repository;

    @Test
    void boundedBufferPreservesOrderAcrossPartialDrainsAndOverflow() {
        var buffer = new Phase7NumericBuffer(2);
        buffer.offer("heartbeat", Map.of("heartbeat", 1L));
        buffer.offer("heartbeat", Map.of("heartbeat", 2L));
        buffer.offer("heartbeat", Map.of("heartbeat", 3L));
        assertThat(buffer.size()).isEqualTo(2);
        assertThat(buffer.drain(1)).extracting(row -> row.get("seq")).containsExactly(1L);
        buffer.offer("heartbeat", Map.of("heartbeat", 4L));
        assertThat(buffer.drain(10)).extracting(row -> row.get("seq")).containsExactly(2L, 3L);
        assertThat(buffer.size()).isZero();
        assertThat(buffer.failure()).isEqualTo(Phase7NumericBuffer.Failure.OVERFLOW);
        assertThatThrownBy(() -> new Phase7NumericBuffer(0)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> new Phase7NumericBuffer(8193)).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void numericJsonRoundTripsAndRejectsUnexpectedTypes() throws Exception {
        String json = Phase7NumericMonitor.json(Map.of("kind", "heartbeat", "heartbeat", 2L, "loop_count", 3));
        var value = new ObjectMapper().readTree(json);
        assertThat(value.get("kind").asText()).isEqualTo("heartbeat");
        assertThat(value.get("heartbeat").asLong()).isEqualTo(2);
        assertThat(value.get("loop_count").asInt()).isEqualTo(3);
        assertThatThrownBy(() -> Phase7NumericMonitor.json(Map.of("unexpected", new Object())))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void monitorReportsOutputFailureOnNextHeartbeatWithoutPropagatingIt() throws Exception {
        var rows = new ArrayList<String>();
        var failOnce = new AtomicBoolean(true);
        try (var monitor = new Phase7NumericMonitor(repository, row -> {
            if (failOnce.getAndSet(false)) throw new IllegalStateException("output unavailable");
            rows.add(row);
        })) {
            assertThatCode(monitor::tick).doesNotThrowAnyException();
            monitor.tick();
            assertThat(rows).hasSize(1);
            var heartbeat = new ObjectMapper().readTree(rows.getFirst());
            assertThat(heartbeat.get("failure").asText()).isEqualTo("OUTPUT");
            assertThat(heartbeat.get("heartbeat").asLong()).isEqualTo(2);
            assertThat(heartbeat.get("schema_version").asInt()).isEqualTo(2);
        }
    }

    @Test
    void STAB_01_regularRepositoryBytesCountsFilesWithoutDependingOnWalkOrder() throws Exception {
        Path nested = Files.createDirectory(repository.resolve("nested"));
        byte[] first = {1, 2, 3};
        byte[] second = {10, 20, 30, 40, 50};
        Path firstFile = Files.write(repository.resolve("first"), first);
        Path secondFile = Files.write(nested.resolve("second"), second);
        var buffer = new Phase7NumericBuffer(2);
        try (var stream = new Phase7GcStream(buffer, repository)) {
            assertThat(stream.repositoryBytes()).isEqualTo(first.length + second.length);
            assertThat(buffer.failure()).isEqualTo(Phase7NumericBuffer.Failure.NONE);
        }
        assertThat(Files.readAllBytes(firstFile)).containsExactly(first);
        assertThat(Files.readAllBytes(secondFile)).containsExactly(second);
        assertThat(Files.isDirectory(nested)).isTrue();
    }

    @Test
    void repositoryReadFailurePreservesFilesAndFailsClosed() throws Exception {
        Path ownedFile = Files.writeString(repository.resolve("owned"), "canary");
        Files.createSymbolicLink(repository.resolve("unexpected-link"), ownedFile);
        var buffer = new Phase7NumericBuffer(2);
        try (var stream = new Phase7GcStream(buffer, repository)) {
            assertThat(stream.repositoryBytes()).isZero();
            assertThat(buffer.failure()).isEqualTo(Phase7NumericBuffer.Failure.REPOSITORY);
        }
        assertThat(Files.readString(ownedFile)).isEqualTo("canary");
    }

    @Test
    void missingRepositoryIsARecordedFailure() {
        var buffer = new Phase7NumericBuffer(2);
        try (var stream = new Phase7GcStream(buffer, repository.resolve("missing"))) {
            assertThat(stream.repositoryBytes()).isZero();
            assertThat(stream.lastFlushEpochMs()).isZero();
            assertThat(buffer.failure()).isEqualTo(Phase7NumericBuffer.Failure.REPOSITORY);
        }
    }

    @Test
    void recordingStillObservesLatencyWhenExistingRecorderThrows() {
        var buffer = new Phase7NumericBuffer(8);
        var observer = new Phase7RedisLatency(buffer);
        var delegate = mock(CommandLatencyRecorder.class);
        doThrow(new IllegalStateException("delegate unavailable")).when(delegate)
                .recordCommandLatency(null, null, CommandType.GET, 1L, 2L);
        var recorder = observer.decorate(delegate);
        assertThat(recorder.isEnabled()).isTrue();
        assertThatThrownBy(() -> recorder.recordCommandLatency(null, null, CommandType.GET, 1L, 2L))
                .isInstanceOf(IllegalStateException.class);
        observer.tick();
        assertThat(buffer.drain(8)).singleElement()
                .satisfies(row -> assertThat(row).containsEntry("count", 1L).containsEntry("command", "GET"));
        observer.close();
        observer.record(CommandType.GET, 1L, 2L);
        observer.tick();
        assertThat(buffer.drain(8)).isEmpty();
    }
}
