package com.ticketing.backend.global.observability;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.resource.DefaultClientResources;
import io.lettuce.core.resource.NettyCustomizer;
import io.lettuce.core.metrics.MicrometerCommandLatencyRecorder;
import io.lettuce.core.metrics.MicrometerOptions;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.netty.channel.Channel;
import io.netty.util.concurrent.EventExecutor;
import java.nio.file.Path;
import java.nio.file.Files;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

/** Owned VM-only Redis/JVM fixture, numeric stdout only. No backend/dev accounts or cloud fault. */
public class Phase7NumericFixture {
    public static void main(String[] args) throws Exception {
        boolean enabled = Boolean.parseBoolean(args[0]);
        Path repository = Path.of(args[1]); int port = Integer.parseInt(args[2]);
        String canary = "phase7-synthetic-private-canary"; System.setProperty("phase7.fixture.secret", canary);
        var buffer = new Phase7NumericBuffer(8192);
        var gc = new Phase7GcStream(buffer, repository);
        var observer = new Phase7RedisLatency(buffer);
        var loop = new AtomicReference<EventExecutor>();
        var registry = new SimpleMeterRegistry();
        var original = DefaultClientResources.builder()
                .commandLatencyRecorder(new MicrometerCommandLatencyRecorder(registry, MicrometerOptions.create()))
                .nettyCustomizer(new NettyCustomizer() {
                    @Override public void afterChannelInitialized(Channel channel) { loop.set(channel.eventLoop()); }
                }).build();
        var client = RedisClient.create(enabled ? observer.decorate(original) : original);
        long start = System.nanoTime(); long cpuStart = ProcessHandle.current().info().totalCpuDuration().orElse(Duration.ZERO).toNanos();
        int timeouts = 0; long repositoryMax = 0; boolean canaryFound = false; boolean settingsExact = false;
        try {
            if (enabled && !gc.start()) throw new IllegalStateException("fixture_gc_start");
            var uri = RedisURI.Builder.redis("127.0.0.1", port).withTimeout(Duration.ofSeconds(2)).build();
            try (var connection = client.connect(uri)) {
                var commands = connection.sync();
                for (int i = 0; i < 20; i++) commands.get("phase7-fixture-private-key");
                connection.setTimeout(Duration.ofMillis(250));
                commands.clientPause(80); Thread.sleep(5); commands.get("phase7-fixture-private-key");
                commands.clientPause(400); Thread.sleep(5);
                try { commands.get("phase7-fixture-private-key"); }
                catch (RedisCommandTimeoutException error) { timeouts++; }
                Thread.sleep(450);
                var submitted = new java.util.concurrent.CountDownLatch(1);
                loop.get().execute(() -> {
                    submitted.countDown();
                    try { Thread.sleep(180); } catch (InterruptedException error) { Thread.currentThread().interrupt(); }
                });
                submitted.await(); if (enabled) observer.tick(); Thread.sleep(230);
                for (int i = 0; i < 8; i++) {
                    byte[][] allocated = new byte[16][];
                    for (int j = 0; j < allocated.length; j++) allocated[j] = new byte[1024 * 1024];
                    allocated = null; System.gc();
                    if (enabled) { observer.tick(); repositoryMax = Math.max(repositoryMax, gc.repositoryBytes()); }
                    Thread.sleep(100);
                }
                Thread.sleep(2400);
                if (enabled) {
                    observer.tick(); repositoryMax = Math.max(repositoryMax, gc.repositoryBytes());
                    var settings = jdk.jfr.FlightRecorder.getFlightRecorder().getRecordings().getFirst().getSettings();
                    settingsExact = settings.keySet().stream().allMatch(key -> Phase7GcStream.EVENTS.stream().anyMatch(name -> key.startsWith(name + "#")));
                    try (var paths = Files.walk(repository)) {
                        for (var path : paths.filter(Files::isRegularFile).toList()) {
                            var raw = Files.readAllBytes(path);
                            canaryFound |= new String(raw, java.nio.charset.StandardCharsets.ISO_8859_1).contains(canary);
                        }
                    }
                    buffer.offer("heartbeat", Map.of("heartbeat", 1L, "failure", buffer.failure().name(),
                        "jfr_flush_epoch_ms", gc.lastFlushEpochMs(), "repository_bytes", repositoryMax,
                        "loop_count", observer.loopCount(), "queued_records", buffer.size()));
                    for (var row : buffer.drain(8192)) System.out.println(Phase7NumericMonitor.json(row));
                }
            }
            long cpu = ProcessHandle.current().info().totalCpuDuration().orElse(Duration.ZERO).toNanos()-cpuStart;
            long rss = Files.lines(Path.of("/proc/self/status")).filter(line -> line.startsWith("VmRSS:"))
                    .mapToLong(line -> Long.parseLong(line.trim().split("\\s+")[1]) * 1024).findFirst().orElse(0);
            System.out.println("{\"fixture_summary\":true,\"enabled\":"+enabled+",\"timeout_count\":"+timeouts+
                ",\"delegate_meter_count\":"+registry.getMeters().size()+",\"repository_max_bytes\":"+repositoryMax+
                ",\"canary_found\":"+canaryFound+",\"selected_settings_only\":"+settingsExact+
                ",\"cpu_ns\":"+cpu+",\"rss_bytes\":"+rss+",\"elapsed_ns\":"+(System.nanoTime()-start)+"}");
        } finally { observer.close(); gc.close(); client.shutdown(); original.shutdown().get(); registry.close(); }
    }
}
