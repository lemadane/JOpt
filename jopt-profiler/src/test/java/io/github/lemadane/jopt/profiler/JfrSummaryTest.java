package io.github.lemadane.jopt.profiler;
import jdk.jfr.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;
import static org.junit.jupiter.api.Assertions.*;
class JfrSummaryTest {
    @TempDir Path temp;
    @Name("jopt.TestEvent") static class TestEvent extends Event {}
    @Test void readsExplicitRecording() throws Exception {
        Path file=temp.resolve("test.jfr");
        try(var recording=new Recording()) {
            recording.enable(TestEvent.class); recording.start(); new TestEvent().commit(); recording.stop(); recording.dump(file);
        }
        assertEquals(1L,JfrSummary.eventCounts(file).get("jopt.TestEvent"));
    }
}
