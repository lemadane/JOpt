package io.github.lemadane.jopt.compiler;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;
import javax.tools.*;
import java.nio.file.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
class CompilerTest {
    @TempDir Path temp;
    String compile(String source, String options) throws Exception {
        Path file = temp.resolve("Sample.java"); Files.writeString(file, source);
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var fm = compiler.getStandardFileManager(diagnostics, null, null)) {
            var task = compiler.getTask(null, fm, diagnostics, List.of("-classpath", System.getProperty("java.class.path"), "-d", temp.toString(),
                "-Xplugin:JOpt " + options + " json=" + temp.resolve("report.json") + " sarif=" + temp.resolve("report.sarif")), null, fm.getJavaFileObjects(file));
            assertTrue(task.call(), diagnostics.getDiagnostics().toString());
        }
        return Files.exists(temp.resolve("report.json")) ? Files.readString(temp.resolve("report.json")) : "";
    }
    @Test void detectsAttributedSymbolsAndWritesReports() throws Exception {
        String report = compile("""
            import java.util.*;
            class Sample {
                String run(List<String> values) {
                    Integer total = 0; Long l=0L; Double d=0.; Float f=0f; Short s=0; Byte b=0; Boolean z=false; Character c='a';
                    var list = new ArrayList<String>(); var buffer = new StringBuffer();
                    String result = "";
                    for (String value : values) { result += value; if(value.matches("[0-9]+")) total++; d += Math.sqrt(144); list.add(new String(value)); }
                    return result;
                }
            }
            """, "mode=SAFE");
        for (String id : List.of("JO001", "JO002", "JO003", "JO004", "JO005", "JO006", "JO007")) assertTrue(report.contains(id), id);
        assertEquals(8, report.split("JO001", -1).length - 1);
        assertFalse(report.contains("APPLIED"));
        assertTrue(Files.readString(temp.resolve("report.sarif")).contains("2.1.0"));
    }
    @Test void respectsAnnotationsAndResolvedTypes() throws Exception {
        String report = compile("""
            import io.github.lemadane.jopt.*;
            class Sample {
                static class StringBuffer {} // Not java.lang.StringBuffer
                @NoOptimize void skip() { Integer n = 0; }
                @Optimize(disabledRules={"JO001"}) void controlled() { Integer n=0; }
                @NoOptimize static class Nested { void skip() { Integer n=0; } }
                void other() { var b = new StringBuffer(); }
            }
            """, "mode=ANALYZE");
        assertEquals("[]\n", report);
    }
    @Test void disabledModeProducesNoReport() throws Exception {
        assertEquals("", compile("class Sample { Integer n(){ Integer x=0; return x; } }", "mode=DISABLED"));
    }
    @Test void globalDisableAndIoStrategy() throws Exception {
        assertEquals("[]\n", compile("class Sample { void n(){ Integer x=0; } }", "disable=JO001 strategy=CPU"));
        assertEquals("[]\n", compile("class Sample { void n(){ Integer x=0; } }", "strategy=IO"));
    }
    @Test void rejectsUnsupportedOptions() {
        assertThrows(RuntimeException.class, () -> compile("class Sample {}", "mode=EXPERIMENTAL"));
    }
}
