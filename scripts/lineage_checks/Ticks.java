import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import jdk.jfr.consumer.RecordingFile;

class Ticks {
    public static void main(String[] args) throws Exception {
        var samples = new ArrayList<Double>();
        var start = Instant.ofEpochMilli(Long.parseLong(args[1]));
        var end = Instant.ofEpochMilli(Long.parseLong(args[2]));
        if (!end.isAfter(start)) throw new IllegalArgumentException("invalid tick telemetry window");
        double gc = 0;
        try (var recording = new RecordingFile(Path.of(args[0]))) {
            while (recording.hasMoreEvents()) {
                var event = recording.readEvent();
                Instant time = event.getStartTime();
                switch (event.getEventType().getName()) {
                    case "minecraft.ServerTickTime" -> {
                        if (!time.isBefore(start) && time.isBefore(end)) {
                            samples.add(event.getDuration("averageTickDuration").toNanos() / 1e6);
                        }
                    }
                    case "jdk.GCPhasePause" -> gc += overlapMillis(time, event.getEndTime(), start, end);
                }
            }
        }
        if (samples.size() < 500) throw new IllegalStateException("incomplete tick telemetry: "+samples.size());
        Collections.sort(samples);
        System.out.printf(java.util.Locale.ROOT,"{\"reports\":%d,\"median_rolling_mspt\":%.4f,\"p95_rolling_mspt\":%.4f,\"gc_ms\":%.3f}%n",
                samples.size(), median(samples), samples.get((int)(samples.size() * .95)), gc); // historical floor-index p95
    }

    static double overlapMillis(Instant begin, Instant end, Instant windowBegin, Instant windowEnd) {
        Instant lower = begin.isAfter(windowBegin) ? begin : windowBegin;
        Instant upper = end.isBefore(windowEnd) ? end : windowEnd;
        return upper.isAfter(lower) ? Duration.between(lower, upper).toNanos() / 1e6 : 0;
    }

    static double median(List<Double> sorted) {
        return (sorted.get((sorted.size() - 1) / 2) + sorted.get(sorted.size() / 2)) / 2.0;
    }
}
