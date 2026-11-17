package com.ticketing.backend.global.observability;

import io.lettuce.core.metrics.CommandLatencyRecorder;
import io.lettuce.core.protocol.ProtocolKeyword;
import io.lettuce.core.protocol.RedisCommand;
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.resource.NettyCustomizer;
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.util.concurrent.EventExecutor;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.net.SocketAddress;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

/** Existing resource/delegate/executor ownership stays with Boot/Lettuce. No new Netty groups. */
public final class Phase7RedisLatency {
    private static final Set<String> COMMANDS = Set.of("GET", "HGET", "HGETALL", "HSET", "ZRANK",
            "EVAL", "EVALSHA", "EVAL_RO", "EVALSHA_RO");
    static final long[] BUCKETS = {1_000_000L, 10_000_000L, 100_000_000L, 1_000_000_000L, Long.MAX_VALUE};
    private final Phase7NumericBuffer buffer;
    private final Map<String, Window> windows = new LinkedHashMap<>();
    private final IdentityHashMap<EventExecutor, Loop> loops = new IdentityHashMap<>();
    private long windowStart = System.currentTimeMillis();
    private volatile boolean closed;
    private static final class Window {
        long count, firstSum, fullSum, firstMax, fullMax;
        final long[] first = new long[5], full = new long[5];
    }
    private record Loop(int number, AtomicBoolean outstanding) {}

    public Phase7RedisLatency(Phase7NumericBuffer buffer) { this.buffer = buffer; }

    synchronized void record(ProtocolKeyword keyword, long first, long full) {
        if (closed) return;
        if (first < 0 || full < first) { buffer.fail(Phase7NumericBuffer.Failure.INVALID_SAMPLE); return; }
        String name = keyword.name();
        String command = COMMANDS.contains(name) ? name : "OTHER";
        var w = windows.computeIfAbsent(command, key -> new Window());
        try {
            w.count = Math.addExact(w.count, 1); w.firstSum = Math.addExact(w.firstSum, first);
            w.fullSum = Math.addExact(w.fullSum, full); w.firstMax = Math.max(w.firstMax, first); w.fullMax = Math.max(w.fullMax, full);
            for (int i = 0; i < BUCKETS.length; i++) if (first <= BUCKETS[i]) { w.first[i]++; break; }
            for (int i = 0; i < BUCKETS.length; i++) if (full <= BUCKETS[i]) { w.full[i]++; break; }
        } catch (ArithmeticException error) { buffer.fail(Phase7NumericBuffer.Failure.INVALID_SAMPLE); }
    }

    public CommandLatencyRecorder decorate(CommandLatencyRecorder delegate) {
        return new CommandLatencyRecorder() {
            @Override public boolean isEnabled() { return true; }
            @Override public void recordCommandLatency(SocketAddress local, SocketAddress remote,
                    RedisCommand<?, ?, ?> command, long first, long full) {
                try { delegate.recordCommandLatency(local, remote, command, first, full); }
                finally { record(command.getType(), first, full); }
            }
            @Override public void recordCommandLatency(SocketAddress local, SocketAddress remote,
                    ProtocolKeyword command, long first, long full) {
                try { delegate.recordCommandLatency(local, remote, command, first, full); }
                finally { record(command, first, full); }
            }
        };
    }

    public synchronized void attach(EventExecutor executor) {
        if (closed || loops.containsKey(executor)) return;
        if (loops.size() == 8) { buffer.fail(Phase7NumericBuffer.Failure.LOOP_LIMIT); return; }
        loops.put(executor, new Loop(loops.size() + 1, new AtomicBoolean()));
    }

    public ClientResources decorate(ClientResources original) {
        var recorder = decorate(original.commandLatencyRecorder());
        var delegate = original.nettyCustomizer();
        var customizer = new NettyCustomizer() {
            @Override public void afterBootstrapInitialized(Bootstrap bootstrap) { delegate.afterBootstrapInitialized(bootstrap); }
            @Override public void afterChannelInitialized(Channel channel) {
                delegate.afterChannelInitialized(channel);
                attach(channel.eventLoop());
            }
        };
        return (ClientResources) Proxy.newProxyInstance(ClientResources.class.getClassLoader(), new Class<?>[]{ClientResources.class},
                (proxy, method, arguments) -> {
                    if (method.getName().equals("commandLatencyRecorder")) return recorder;
                    if (method.getName().equals("nettyCustomizer")) return customizer;
                    try { return method.invoke(original, arguments); }
                    catch (InvocationTargetException error) { throw error.getCause(); }
                });
    }

    public synchronized int loopCount() { return loops.size(); }

    public synchronized void tick() {
        if (closed) return;
        long end = System.currentTimeMillis();
        if (end < windowStart) buffer.fail(Phase7NumericBuffer.Failure.INVALID_SAMPLE);
        for (var entry : windows.entrySet()) {
            Window w = entry.getValue();
            var fields = new LinkedHashMap<String, Object>();
            fields.put("command", entry.getKey()); fields.put("start_epoch_ms", windowStart); fields.put("end_epoch_ms", end);
            fields.put("count", w.count); fields.put("first_response_sum_ns", w.firstSum); fields.put("completion_sum_ns", w.fullSum);
            fields.put("first_response_max_ns", w.firstMax); fields.put("completion_max_ns", w.fullMax);
            for (int i = 0; i < 5; i++) { fields.put("first_bucket_" + i, w.first[i]); fields.put("completion_bucket_" + i, w.full[i]); }
            buffer.offer("redis_client_window", fields);
        }
        windows.clear(); windowStart = end;
        for (var entry : loops.entrySet()) {
            Loop loop = entry.getValue();
            if (!loop.outstanding.compareAndSet(false, true)) {
                buffer.offer("event_loop_pending", Map.of("loop_number", loop.number)); continue;
            }
            long scheduled = System.nanoTime(); long epoch = System.currentTimeMillis();
            try {
                entry.getKey().execute(() -> {
                    try {
                        if (!closed) buffer.offer("event_loop_lag", Map.of("loop_number", loop.number,
                                "scheduled_epoch_ms", epoch, "lag_ns", Math.max(0, System.nanoTime() - scheduled)));
                    } finally { loop.outstanding.set(false); }
                });
            } catch (RuntimeException error) {
                loop.outstanding.set(false); buffer.fail(Phase7NumericBuffer.Failure.LOOP_REJECTED);
            }
        }
    }

    public synchronized void close() { closed = true; windows.clear(); loops.clear(); }
}
