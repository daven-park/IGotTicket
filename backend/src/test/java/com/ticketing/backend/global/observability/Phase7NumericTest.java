package com.ticketing.backend.global.observability;

import io.lettuce.core.metrics.CommandLatencyRecorder;
import io.lettuce.core.protocol.CommandType;
import io.lettuce.core.resource.ClientResources;
import io.netty.util.concurrent.EventExecutor;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class Phase7NumericTest {
    @Test void disabledByDefaultAndForbiddenInProduction() {
        var runner = new ApplicationContextRunner().withUserConfiguration(Phase7NumericConfiguration.class);
        runner.run(c -> assertThat(c).doesNotHaveBean(Phase7NumericMonitor.class));
        runner.withPropertyValues("phase7.numeric.enabled=true", "spring.profiles.active=prod")
                .run(c -> assertThat(c).doesNotHaveBean(Phase7NumericMonitor.class));
        runner.withPropertyValues("phase7.numeric.enabled=true", "spring.profiles.active=dev,production")
                .run(c -> assertThat(c).doesNotHaveBean(Phase7NumericMonitor.class));
    }
    @Test void overflowIsStickyAndNoSequenceSilentlySkipped() {
        var buffer = new Phase7NumericBuffer(1);
        buffer.offer("event_loop_lag", Map.of("lag_ns", 1L));
        buffer.offer("event_loop_lag", Map.of("lag_ns", 2L));
        assertThat(buffer.failure()).isEqualTo(Phase7NumericBuffer.Failure.OVERFLOW);
        assertThat(buffer.drain(10)).hasSize(1);
        buffer.fail(Phase7NumericBuffer.Failure.OUTPUT);
        assertThat(buffer.failure()).isEqualTo(Phase7NumericBuffer.Failure.OVERFLOW);
    }
    @Test void delegatesMetricsAndDropsEndpointCommandArguments() {
        var b = new Phase7NumericBuffer(20); var observer = new Phase7RedisLatency(b);
        var delegate = mock(CommandLatencyRecorder.class); var recorder = observer.decorate(delegate);
        recorder.recordCommandLatency(null, null, CommandType.GET, 2_000_000, 3_000_000);
        recorder.recordCommandLatency(null, null, CommandType.AUTH, 1_000_000, 2_000_000);
        verify(delegate).recordCommandLatency(null, null, CommandType.GET, 2_000_000, 3_000_000);
        observer.tick();
        var rows = b.drain(20);
        assertThat(rows).hasSize(2);
        assertThat(rows.getFirst()).containsEntry("command", "GET").containsEntry("count", 1L)
                .containsEntry("first_bucket_1", 1L).containsEntry("completion_bucket_1", 1L);
        assertThat(rows.getLast()).containsEntry("command", "OTHER");
        assertThat(rows.toString()).doesNotContain("AUTH", "address", "args", "key");
        observer.tick(); assertThat(b.drain(20)).isEmpty(); // no completed commands is no sample, not zero latency
    }
    @Test void resourceOwnershipAndOtherMethodsAreDelegated() {
        var original = mock(ClientResources.class);
        when(original.commandLatencyRecorder()).thenReturn(CommandLatencyRecorder.disabled());
        when(original.nettyCustomizer()).thenReturn(new io.lettuce.core.resource.NettyCustomizer() {});
        when(original.ioThreadPoolSize()).thenReturn(4);
        var wrapper = new Phase7RedisLatency(new Phase7NumericBuffer(20)).decorate(original);
        assertThat(wrapper.ioThreadPoolSize()).isEqualTo(4);
        assertThat(wrapper.commandLatencyRecorder()).isNotSameAs(original.commandLatencyRecorder());
        wrapper.shutdown(); verify(original).shutdown();
        verify(original, never()).mutate(); verify(original, never()).eventLoopGroupProvider();
    }
    @Test void oneOutstandingTaskAndCloseDoNotCreateOrShutdownExecutors() {
        var b = new Phase7NumericBuffer(20); var observer = new Phase7RedisLatency(b);
        var executor = mock(EventExecutor.class); var task = new AtomicReference<Runnable>();
        doAnswer(call -> { task.set(call.getArgument(0)); return null; }).when(executor).execute(any());
        observer.attach(executor); observer.attach(executor);
        observer.tick(); observer.tick(); verify(executor, times(1)).execute(any());
        assertThat(b.drain(20)).extracting(r -> r.get("kind")).containsExactly("event_loop_pending");
        task.get().run(); assertThat(b.drain(20)).extracting(r -> r.get("kind")).containsExactly("event_loop_lag");
        observer.tick(); observer.close(); task.get().run();
        assertThat(b.drain(20)).isEmpty(); verify(executor, never()).shutdownGracefully();
    }
    @Test void invalidLatencyLoopLimitAndRejectedExecutionAreFailures() {
        var b = new Phase7NumericBuffer(20); var observer = new Phase7RedisLatency(b);
        observer.record(CommandType.GET, 2, 1);
        assertThat(b.failure()).isEqualTo(Phase7NumericBuffer.Failure.INVALID_SAMPLE);
        var capped = new Phase7NumericBuffer(20); var cappedObserver = new Phase7RedisLatency(capped);
        for (int i = 0; i < 9; i++) cappedObserver.attach(mock(EventExecutor.class));
        assertThat(cappedObserver.loopCount()).isEqualTo(8);
        assertThat(capped.failure()).isEqualTo(Phase7NumericBuffer.Failure.LOOP_LIMIT);
        var rejected = new Phase7NumericBuffer(20); var rejectedObserver = new Phase7RedisLatency(rejected);
        var executor = mock(EventExecutor.class); doThrow(new java.util.concurrent.RejectedExecutionException("private"))
                .when(executor).execute(any()); rejectedObserver.attach(executor); rejectedObserver.tick();
        assertThat(rejected.failure()).isEqualTo(Phase7NumericBuffer.Failure.LOOP_REJECTED);
    }
    @Test void heartbeatContainsBracketedClockAndJvmIdentity() {
        var row = Phase7NumericMonitor.heartbeatFields(1, "NONE", 1, 1, 1, 0);
        assertThat(((Number) row.get("clock_after_ns")).longValue())
                .isGreaterThanOrEqualTo(((Number) row.get("clock_before_ns")).longValue());
        assertThat(((Number) row.get("clock_epoch_ms")).longValue())
                .isGreaterThanOrEqualTo(((Number) row.get("jvm_start_epoch_ms")).longValue());
        var buffer = new Phase7NumericBuffer(1); buffer.offer("heartbeat", row);
        assertThat(buffer.drain(1).getFirst()).containsEntry("schema_version", 2);
    }
    @Test void repositoryRequiresOneExactBoundedJvmOption() {
        var path = java.nio.file.Path.of("/owned/repository");
        String expected = "-XX:FlightRecorderOptions=repository=" + path + ",maxchunksize=1m";
        assertThat(Phase7GcStream.repositoryOptions(java.util.List.of("-Xmx32m", expected), path)).isTrue();
        for (var args : java.util.List.of(java.util.List.<String>of(), java.util.List.of(expected, expected),
                java.util.List.of(expected.replace(",maxchunksize=1m", "")),
                java.util.List.of(expected.replace("1m", "12m")),
                java.util.List.of(expected.replace("/owned/", "/other/")),
                java.util.List.of(expected + ",stackdepth=128"),
                java.util.List.of(expected, "-XX:StartFlightRecording=disk=false"),
                java.util.List.of(expected, "-XX:FlightRecorderOptions=stackdepth=128"))) {
            assertThat(Phase7GcStream.repositoryOptions(args, path)).isFalse();
        }
    }

    @Test void epochAndExactEventAllowlist() {
        assertThat(Phase7GcStream.epoch(java.time.Instant.ofEpochSecond(1, 2))).isEqualTo(1_000_000_002L);
        assertThat(Phase7GcStream.EVENTS).containsExactlyInAnyOrder("jdk.GCPhasePause", "jdk.GarbageCollection", "jdk.DataLoss");
    }
}
