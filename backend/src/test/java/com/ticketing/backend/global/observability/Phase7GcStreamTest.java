package com.ticketing.backend.global.observability;

import jdk.jfr.EventSettings;
import jdk.jfr.EventType;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingStream;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.RandomAccessFile;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

import static com.ticketing.backend.global.observability.Phase7NumericBuffer.Failure.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class Phase7GcStreamTest {
    @TempDir Path repository;

    @Test
    @DisplayName("EC2-SPLIT-03-BE-01 JFR availability, ownership and repository guards reject startup")
    void rejectsUnownedOrInvalidRepositories() throws Exception {
        var runtime = mock(RuntimeMXBean.class);
        var recorder = mock(FlightRecorder.class);
        var other = mock(Recording.class);
        var ownedOptions = List.of("-XX:FlightRecorderOptions=repository=" + repository + ",maxchunksize=1m");
        try (var jfr = mockStatic(FlightRecorder.class); var vm = mockStatic(ManagementFactory.class)) {
            vm.when(ManagementFactory::getRuntimeMXBean).thenReturn(runtime);
            jfr.when(FlightRecorder::getFlightRecorder).thenReturn(recorder);
            assertRejected(repository, JFR_UNAVAILABLE);

            jfr.when(FlightRecorder::isAvailable).thenReturn(true);
            when(recorder.getRecordings()).thenReturn(List.of(other));
            assertRejected(repository, JFR_SHARED);

            when(recorder.getRecordings()).thenReturn(List.of());
            when(runtime.getInputArguments()).thenReturn(List.of());
            assertRejected(repository, REPOSITORY);

            Path absent = repository.resolve("missing");
            when(runtime.getInputArguments()).thenReturn(List.of("-XX:FlightRecorderOptions=repository=" + absent + ",maxchunksize=1m"));
            assertRejected(absent, REPOSITORY);

            when(runtime.getInputArguments()).thenReturn(ownedOptions);
            Path canary = Files.createFile(repository.resolve("occupied"));
            assertRejected(repository, REPOSITORY);
            assertThat(canary).exists();
            Files.delete(canary);

            assertRejected(repository, JFR_UNAVAILABLE);
            when(recorder.getEventTypes()).thenThrow(new IllegalStateException("fixture"));
            assertRejected(repository, JFR_STREAM);
        }
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-01 only selected callbacks emit numeric observations")
    void observesSelectedEventsWithoutRecordingToDisk() {
        var recorder = mock(FlightRecorder.class);
        var recording = mock(Recording.class);
        var runtime = mock(RuntimeMXBean.class);
        var buffer = new Phase7NumericBuffer(16);
        var settings = mock(EventSettings.class, RETURNS_SELF);
        var callbacks = new HashMap<String, Consumer<RecordedEvent>>();
        List<EventType> eventTypes = Phase7GcStream.EVENTS.stream().map(name -> {
            var type = mock(EventType.class);
            when(type.getName()).thenReturn(name);
            return type;
        }).toList();
        when(recorder.getEventTypes()).thenReturn(eventTypes);
        when(recorder.getRecordings()).thenReturn(List.<Recording>of(), List.of(recording));
        when(recording.getId()).thenReturn(7L);
        when(runtime.getInputArguments()).thenReturn(List.of("-XX:FlightRecorderOptions=repository=" + repository + ",maxchunksize=1m"));

        try (var jfr = mockStatic(FlightRecorder.class); var vm = mockStatic(ManagementFactory.class);
             var streams = mockConstruction(RecordingStream.class, (fixture, context) -> {
                 when(fixture.enable(anyString())).thenReturn(settings);
                 doAnswer(call -> { callbacks.put(call.getArgument(0), call.getArgument(1)); return null; })
                         .when(fixture).onEvent(anyString(), any());
             }); var stream = new Phase7GcStream(buffer, repository)) {
            jfr.when(FlightRecorder::isAvailable).thenReturn(true);
            jfr.when(FlightRecorder::getFlightRecorder).thenReturn(recorder);
            vm.when(ManagementFactory::getRuntimeMXBean).thenReturn(runtime);
            assertThat(stream.start()).isTrue();
            var fixture = streams.constructed().getFirst();
            verify(fixture).startAsync();
            assertThat(callbacks.keySet()).containsExactlyInAnyOrderElementsOf(Phase7GcStream.EVENTS);
            verify(settings, times(3)).withoutStackTrace();
            verify(settings, times(3)).withThreshold(Duration.ZERO);

            var flush = org.mockito.ArgumentCaptor.forClass(Runnable.class);
            var close = org.mockito.ArgumentCaptor.forClass(Runnable.class);
            verify(fixture).onFlush(flush.capture());
            verify(fixture).onClose(close.capture());
            assertThat(stream.lastFlushEpochMs()).isZero();
            flush.getValue().run();
            assertThat(stream.lastFlushEpochMs()).isPositive();

            RecordedEvent event = mock(RecordedEvent.class);
            when(event.getStartTime()).thenReturn(Instant.ofEpochSecond(1, 1));
            when(event.getEndTime()).thenReturn(Instant.ofEpochSecond(1, 4));
            when(event.getDuration()).thenReturn(Duration.ofNanos(3));
            when(event.getLong("gcId")).thenReturn(9L);
            when(event.getLong("amount")).thenReturn(15L);
            when(event.getLong("total")).thenReturn(18L);
            callbacks.get("jdk.GCPhasePause").accept(event);
            callbacks.get("jdk.GarbageCollection").accept(event);
            var rows = buffer.drain(2);
            assertThat(rows).extracting(row -> row.get("kind")).containsExactly("gc_pause", "gc_cycle");
            for (Map<String, Object> row : rows) {
                assertThat(row).containsEntry("gc_id", 9L).containsEntry("start_epoch_ns", 1_000_000_001L)
                        .containsEntry("end_epoch_ns", 1_000_000_004L).containsEntry("duration_ns", 3L);
            }
            assertThat(buffer.failure()).isEqualTo(NONE);
            callbacks.get("jdk.DataLoss").accept(event);
            assertThat(buffer.drain(1).getFirst()).containsEntry("kind", "jfr_data_loss")
                    .containsEntry("amount_bytes", 15L).containsEntry("total_bytes", 18L);
            assertThat(buffer.failure()).isEqualTo(JFR_DATA_LOSS);
            stream.close();
            close.getValue().run();
            assertThat(buffer.failure()).isEqualTo(JFR_DATA_LOSS);
        }
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-01 repository accounting rejects a symlink, overflow and another recorder")
    void accountsOnlyForOwnedRepositoryFiles() throws Exception {
        var recorder = mock(FlightRecorder.class);
        var owned = Files.write(repository.resolve("test-chunk"), new byte[11]);
        try (var jfr = mockStatic(FlightRecorder.class)) {
            jfr.when(FlightRecorder::getFlightRecorder).thenReturn(recorder);
            var buffer = new Phase7NumericBuffer(2);
            try (var stream = new Phase7GcStream(buffer, repository)) {
                assertThat(stream.repositoryBytes()).isEqualTo(11);
                assertThat(buffer.failure()).isEqualTo(NONE);
            }

            var link = Files.createSymbolicLink(repository.resolve("test-link"), owned);
            assertRepositoryResult(repository, 0, REPOSITORY);
            Files.delete(link);

            try (var file = new RandomAccessFile(owned.toFile(), "rw")) {
                file.setLength(16 * 1024 * 1024 + 1);
            }
            assertRepositoryResult(repository, 16 * 1024 * 1024 + 1, REPOSITORY);

            var other = mock(Recording.class);
            when(other.getId()).thenReturn(11L);
            when(recorder.getRecordings()).thenReturn(List.of(other));
            assertRepositoryResult(repository, 16 * 1024 * 1024 + 1, JFR_SHARED);
            assertThat(owned).exists();
        }
    }

    private static void assertRejected(Path repository, Phase7NumericBuffer.Failure expected) {
        var buffer = new Phase7NumericBuffer(2);
        try (var stream = new Phase7GcStream(buffer, repository)) {
            assertThat(stream.start()).isFalse();
            assertThat(buffer.failure()).isEqualTo(expected);
            assertThat(buffer.drain(2)).isEmpty();
        }
    }

    private static void assertRepositoryResult(Path repository, long bytes, Phase7NumericBuffer.Failure expected) {
        var buffer = new Phase7NumericBuffer(2);
        try (var stream = new Phase7GcStream(buffer, repository)) {
            assertThat(stream.repositoryBytes()).isEqualTo(bytes);
            assertThat(buffer.failure()).isEqualTo(expected);
        }
    }
}
