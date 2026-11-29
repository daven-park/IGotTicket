package com.ticketing.backend.global.observability;

import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.metrics.CommandLatencyRecorder;
import io.lettuce.core.protocol.CommandType;
import io.lettuce.core.protocol.RedisCommand;
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.resource.NettyCustomizer;
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.EventLoop;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.sql.SQLTimeoutException;

import static com.ticketing.backend.global.observability.Phase7NumericBuffer.Failure.INVALID_SAMPLE;
import static com.ticketing.backend.global.observability.Phase7RequestDiagnostics.Code.UNKNOWN;
import static com.ticketing.backend.global.observability.Phase7RequestDiagnostics.Source.CONTROLLER;
import static com.ticketing.backend.global.observability.Phase7RequestDiagnostics.Source.JWT_REVOCATION;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

class Phase7NumericReleaseTest {
    @Test
    @DisplayName("EC2-SPLIT-03-BE-03 closed latency observation preserves client ownership and emits nothing")
    void closedObserverDiscardsNewSamplesAndLoops() {
        var buffer = new Phase7NumericBuffer(8);
        var observer = new Phase7RedisLatency(buffer);
        var loop = mock(EventLoop.class);
        observer.record(CommandType.GET, -1, 1);
        assertThat(buffer.failure()).isEqualTo(INVALID_SAMPLE);
        observer.tick();
        assertThat(buffer.drain(8)).isEmpty();

        observer.close();
        observer.attach(loop);
        observer.record(CommandType.GET, 1, 1);
        observer.tick();
        assertThat(observer.loopCount()).isZero();
        assertThat(buffer.drain(8)).isEmpty();
        verifyNoInteractions(loop);
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-03 latency wrapper preserves delegate errors and numeric observations")
    void nestedClientDelegatesRetainFailureIdentity() {
        var buffer = new Phase7NumericBuffer(8);
        var observer = new Phase7RedisLatency(buffer);
        var resources = mock(ClientResources.class);
        var customizer = mock(NettyCustomizer.class);
        var delegate = mock(CommandLatencyRecorder.class);
        var failure = new IllegalStateException("synthetic delegate failure");
        when(resources.nettyCustomizer()).thenReturn(customizer);
        when(resources.commandLatencyRecorder()).thenReturn(delegate);
        when(resources.ioThreadPoolSize()).thenThrow(failure);

        var wrapped = observer.decorate(resources);
        assertThatThrownBy(wrapped::ioThreadPoolSize).isSameAs(failure);
        var bootstrap = mock(Bootstrap.class);
        var channel = mock(Channel.class);
        var loop = mock(EventLoop.class);
        when(channel.eventLoop()).thenReturn(loop);
        wrapped.nettyCustomizer().afterBootstrapInitialized(bootstrap);
        wrapped.nettyCustomizer().afterChannelInitialized(channel);
        verify(customizer).afterBootstrapInitialized(bootstrap);
        verify(customizer).afterChannelInitialized(channel);
        assertThat(observer.loopCount()).isEqualTo(1);

        @SuppressWarnings("unchecked") RedisCommand<byte[], byte[], String> command = mock(RedisCommand.class);
        when(command.getType()).thenReturn(CommandType.GET);
        doThrow(failure).when(delegate).recordCommandLatency(null, null, command, 1L, 2L);
        assertThat(wrapped.commandLatencyRecorder().isEnabled()).isTrue();
        assertThatThrownBy(() -> wrapped.commandLatencyRecorder().recordCommandLatency(null, null, command, 1L, 2L))
                .isSameAs(failure);
        observer.tick();
        assertThat(buffer.drain(8)).singleElement().satisfies(row -> assertThat(row)
                .containsEntry("command", "GET").containsEntry("count", 1L)
                .containsEntry("first_response_sum_ns", 1L).containsEntry("completion_sum_ns", 2L));
        observer.close();
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-03 incompatible and over-depth exception chains remain unclassified")
    void treatsConflictingAndExcessiveDiagnosticChainsAsUnknown() {
        var sql = new SQLTimeoutException("synthetic database timeout");
        var redis = new RedisCommandTimeoutException("synthetic Redis timeout");
        sql.initCause(new RedisCommandTimeoutException("nested"));
        redis.initCause(new SQLTimeoutException("nested"));
        assertThat(Phase7RequestDiagnostics.classify(CONTROLLER, sql)).isEqualTo(UNKNOWN);
        assertThat(Phase7RequestDiagnostics.classify(CONTROLLER, redis)).isEqualTo(UNKNOWN);
        assertThat(Phase7RequestDiagnostics.classify(JWT_REVOCATION, new SQLTimeoutException())).isEqualTo(UNKNOWN);

        Throwable deep = new SQLTimeoutException();
        for (int depth = 0; depth < 32; depth++) {
            deep = new IllegalStateException("synthetic wrapper", deep);
        }
        assertThat(Phase7RequestDiagnostics.classify(CONTROLLER, deep)).isEqualTo(UNKNOWN);
    }
}
