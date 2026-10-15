import jdk.jfr.FlightRecorder;
import jdk.jfr.consumer.RecordingStream;
import java.nio.file.*;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.atomic.AtomicLong;

/** VM-only selected-event filesystem probe. Never reads/exports chunk contents. */
public final class Phase7JfrRepositoryProbe {
    private static volatile byte[] allocation;
    public static void main(String[] args) throws Exception {
        Path repository = Path.of(args[0]);
        int seconds = Integer.parseInt(args[1]);
        int delayMs = Integer.parseInt(args[2]);
        int idleSeconds = Integer.parseInt(args[3]);
        if (seconds < 1 || seconds > 1200 || delayMs < 0 || delayMs > 100 || idleSeconds < 0 || idleSeconds > seconds)
            throw new IllegalArgumentException("probe_arguments");
        AtomicLong events = new AtomicLong(), flush = new AtomicLong(), losses = new AtomicLong(), errors = new AtomicLong(), deliveryLag = new AtomicLong();
        long start = System.nanoTime();
        try (RecordingStream stream = new RecordingStream()) {
            stream.setMaxAge(Duration.ofSeconds(60)); stream.setMaxSize(8 * 1024 * 1024); stream.setOrdered(true);
            for (String name : List.of("jdk.GCPhasePause", "jdk.GarbageCollection", "jdk.DataLoss"))
                stream.enable(name).withoutStackTrace().withThreshold(Duration.ZERO);
            stream.onEvent(e -> {
                events.incrementAndGet();
                deliveryLag.accumulateAndGet(Math.max(0, Duration.between(e.getEndTime(), java.time.Instant.now()).toNanos()), Math::max);
                if (e.getEventType().getName().equals("jdk.DataLoss")) losses.incrementAndGet();
                if (delayMs > 0) try { Thread.sleep(delayMs); } catch (InterruptedException ex) { Thread.currentThread().interrupt(); }
            });
            stream.onError(error -> errors.incrementAndGet());
            stream.onFlush(() -> flush.set(System.currentTimeMillis())); stream.startAsync();
            Thread gc = new Thread(() -> {
                while (!Thread.currentThread().isInterrupted()) {
                    if ((System.nanoTime() - start) / 1e9 >= idleSeconds) allocation = new byte[64 * 1024];
                    else try { Thread.sleep(100); } catch (InterruptedException ex) { return; }
                }
            });
            gc.setDaemon(true); gc.start();
            try {
                while ((System.nanoTime() - start) / 1e9 < seconds) {
                    List<String> files = new ArrayList<>(); long total = 0;
                    try (var paths = Files.walk(repository)) {
                        for (Path path : paths.filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS)).toList()) {
                            try {
                                var a = Files.readAttributes(path, java.nio.file.attribute.BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
                                total += a.size();
                                files.add("{\"inode\":" + Files.getAttribute(path,"unix:ino") + ",\"bytes\":" + a.size() + ",\"modified_epoch_ms\":" + a.lastModifiedTime().toMillis() + "}");
                            } catch (NoSuchFileException ignored) { /* JFR owns concurrent retention. */ }
                        }
                    }
                    var bean = java.lang.management.ManagementFactory.getMemoryMXBean();
                    var os = (com.sun.management.OperatingSystemMXBean)java.lang.management.ManagementFactory.getOperatingSystemMXBean();
                    System.out.println("{\"elapsed_seconds\":"+(System.nanoTime()-start)/1e9+",\"epoch_ms\":"+System.currentTimeMillis()+",\"repository_bytes\":"+total+",\"files\":["+String.join(",",files)+"],\"events\":"+events.get()+",\"max_event_delivery_lag_ns\":"+deliveryLag.get()+",\"loss_events\":"+losses.get()+",\"stream_errors\":"+errors.get()+",\"flush_epoch_ms\":"+flush.get()+",\"heap_bytes\":"+bean.getHeapMemoryUsage().getUsed()+",\"process_cpu_ns\":"+os.getProcessCpuTime()+"}");
                    String reason = total > 16 * 1024 * 1024 ? "repository_budget"
                            : errors.get() > 0 ? "stream_error" : losses.get() > 0 ? "data_loss"
                            : (System.nanoTime()-start)/1e9 > 5 && System.currentTimeMillis()-flush.get() > 5000 ? "flush_stale" : null;
                    if (reason != null) { System.out.println("{\"stop_reason\":\""+reason+"\"}"); break; }
                    Thread.sleep(200);
                }
            } finally { gc.interrupt(); gc.join(5000); }
        }
        System.out.println("{\"closed\":true,\"remaining_recordings\":"+FlightRecorder.getFlightRecorder().getRecordings().size()+"}");
    }
}
