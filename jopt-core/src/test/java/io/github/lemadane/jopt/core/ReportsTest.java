package io.github.lemadane.jopt.core;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class ReportsTest {
    @Test void escapesUntrustedSourceText() {
        assertEquals("\"a\\n\\\"\\\\\\u0000\"",Reports.quote("a\n\"\\\0"));
    }
}
