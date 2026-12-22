import io.github.lemadane.jopt.profiler.JfrSummary;
import jdk.jfr.*;
import java.nio.file.Path;

public class RecordingConsumer {
    @Name("jopt.E2E") static class Sample extends Event {}
    public static void main(String[] args) throws Exception {
        Path file = Path.of(args[0]);
        try (var recording = new Recording()) {
            recording.enable(Sample.class); recording.start();
            new Sample().commit(); new Sample().commit();
            recording.stop(); recording.dump(file);
        }
        var counts = JfrSummary.eventCounts(file);
        if (!Long.valueOf(2).equals(counts.get("jopt.E2E"))) throw new AssertionError(counts);
        try { counts.put("changed", 1L); throw new AssertionError(); } catch (UnsupportedOperationException expected) {}
        System.out.println("JFR_OK");
    }
}
