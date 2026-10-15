package com.ticketing.backend.global.observability;

import java.nio.file.*;

/** Standalone VM-only integration probe: compile with the production stream and buffer. */
public final class Phase7GcStreamProbe {
    private static volatile byte[] allocation;
    public static void main(String[] args) throws Exception {
        Path repo = Path.of(args[0]);
        String mode = args[1];
        int seconds = Integer.parseInt(args[2]);
        if (!java.util.Set.of("soak", "overflow", "start").contains(mode) || seconds < 1 || seconds > 1200)
            throw new IllegalArgumentException("probe_arguments");
        var buffer = new Phase7NumericBuffer(8192);
        long start = System.nanoTime(), lastSequence = 0, drained = 0, max = 0;
        Thread gc = new Thread(() -> {
            while (!Thread.currentThread().isInterrupted()) {
                allocation = new byte[64 * 1024];
                try { Thread.sleep(1); } catch (InterruptedException ex) { return; }
            }
        });
        gc.setDaemon(true);
        try (var stream = new Phase7GcStream(buffer, repo)) {
            boolean started = stream.start();
            System.out.println("{\"started\":" + started + ",\"failure\":\""+buffer.failure()+"\"}");
            if (started && !mode.equals("start")) {
                gc.start();
                while ((System.nanoTime() - start) / 1e9 < seconds) {
                    if (mode.equals("overflow") && (System.nanoTime()-start)/1e9 > 2) {
                        // Synthetic owned file; never delete or truncate a retained JFR chunk.
                        try (var file = new java.io.RandomAccessFile(repo.resolve("budget-canary").toFile(), "rw")) {
                            file.setLength(17 * 1024 * 1024);
                        }
                    }
                    long bytes = stream.repositoryBytes(); max = Math.max(max, bytes);
                    for (var row : buffer.drain(8192)) {
                        long seq = ((Number)row.get("seq")).longValue();
                        if (seq != lastSequence + 1) throw new IllegalStateException("probe_sequence_gap");
                        lastSequence = seq; drained++;
                    }
                    System.out.println("{\"elapsed_seconds\":"+(System.nanoTime()-start)/1e9+",\"repository_bytes\":"+bytes+",\"flush_epoch_ms\":"+stream.lastFlushEpochMs()+",\"epoch_ms\":"+System.currentTimeMillis()+",\"sequence\":"+lastSequence+",\"failure\":\""+buffer.failure()+"\"}");
                    if (buffer.failure() != Phase7NumericBuffer.Failure.NONE) break;
                    Thread.sleep(200);
                }
            }
        } finally { gc.interrupt(); if (gc.isAlive()) gc.join(5000); }
        System.out.println("{\"closed\":true,\"remaining_recordings\":"+jdk.jfr.FlightRecorder.getFlightRecorder().getRecordings().size()+",\"failure\":\""+buffer.failure()+"\",\"max_repository_bytes\":"+max+",\"drained\":"+drained+"}");
    }
}
