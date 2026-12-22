package io.github.lemadane.jopt.profiler;
import jdk.jfr.consumer.RecordingFile;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
/** Offline event counts from a user-supplied JFR recording. Never starts recording. */
public final class JfrSummary {
    private JfrSummary() {}
    public static Map<String, Long> eventCounts(Path recording) throws IOException {
        var counts = new TreeMap<String, Long>();
        try (var file = new RecordingFile(recording)) {
            while (file.hasMoreEvents()) counts.merge(file.readEvent().getEventType().getName(), 1L, Long::sum);
        }
        return Collections.unmodifiableMap(counts);
    }
    public static void main(String[] args) throws IOException {
        if (args.length != 1) throw new IllegalArgumentException("Usage: JfrSummary RECORDING.jfr");
        eventCounts(Path.of(args[0])).forEach((event, count) -> System.out.println(event + "=" + count));
    }
}
