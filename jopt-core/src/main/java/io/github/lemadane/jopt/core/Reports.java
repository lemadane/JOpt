package io.github.lemadane.jopt.core;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.List;
import java.util.stream.Collectors;
/** Deterministic JSON/SARIF serialization without runtime dependencies. */
public final class Reports {
    private Reports() {}
    public static String quote(String value) {
        var out = new StringBuilder("\"");
        for (char c : value.toCharArray()) {
            switch (c) {
                case '"' -> out.append("\\\"");
                case '\\' -> out.append("\\\\");
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                default -> { if (c < 32 || Character.isSurrogate(c)) out.append(String.format("\\u%04x", (int)c)); else out.append(c); }
            }
        }
        return out.append('"').toString();
    }
    public static String json(List<Finding> findings) {
        return findings.stream().map(f -> "{\"source\":" + quote(f.source()) + ",\"line\":" + f.line()
            + ",\"ruleId\":" + quote(f.ruleId()) + ",\"strategy\":" + quote(f.strategy().name())
            + ",\"status\":" + quote(f.status().name()) + ",\"message\":" + quote(f.message())
            + ",\"correction\":" + quote(f.correction()) + "}").collect(Collectors.joining(",", "[", "]"));
    }
    public static String sarif(List<Finding> findings) {
        String results = findings.stream().map(f -> "{\"ruleId\":" + quote(f.ruleId())
            + ",\"level\":\"note\",\"message\":{\"text\":" + quote(f.message() + " " + f.correction())
            + "},\"properties\":{\"status\":" + quote(f.status().name()) + "},\"locations\":[{\"physicalLocation\":{\"artifactLocation\":{\"uri\":"
            + quote(f.source()) + "},\"region\":{\"startLine\":" + Math.max(1, f.line()) + "}}}]}")
            .collect(Collectors.joining(","));
        return "{\"version\":\"2.1.0\",\"$schema\":\"https://json.schemastore.org/sarif-2.1.0.json\",\"runs\":[{\"tool\":{\"driver\":{\"name\":\"JOpt\"}},\"results\":[" + results + "]}]}";
    }
    public static void write(Path path, String contents) throws IOException {
        Path absolute = path.toAbsolutePath();
        Files.createDirectories(absolute.getParent());
        Path temp = Files.createTempFile(absolute.getParent(), ".jopt-", ".tmp");
        try {
            Files.writeString(temp, contents + "\n", StandardCharsets.UTF_8);
            try { Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING); }
            catch (AtomicMoveNotSupportedException e) { Files.move(temp, absolute, StandardCopyOption.REPLACE_EXISTING); }
        } finally { Files.deleteIfExists(temp); }
    }
}
