package io.github.lemadane.jopt.optimizer;
import io.github.lemadane.jopt.*;
import io.github.lemadane.jopt.core.*;
import java.nio.file.*;
import java.util.*;
/** Transforms a directory into a separate, empty output directory. Never rewrites input classes. */
public final class OptimizerCli {
    private OptimizerCli() {}
    private static Path canonicalDestination(Path path) throws java.io.IOException {
        Path absolute = path.toAbsolutePath().normalize();
        Path ancestor = absolute;
        while (!Files.exists(ancestor, LinkOption.NOFOLLOW_LINKS)) ancestor = ancestor.getParent();
        return ancestor.toRealPath().resolve(ancestor.relativize(absolute));
    }
    public static void main(String[] args) throws Exception {
        if (args.length < 2 || args.length > 5) throw new IllegalArgumentException("Usage: INPUT_DIR OUTPUT_DIR [SAFE|ANALYZE|DISABLED] [REPORT.json] [disabled rule IDs]");
        Path input = Path.of(args[0]).toRealPath();
        Path output = canonicalDestination(Path.of(args[1]));
        Path report = args.length > 3 && !args[3].equals("-") ? canonicalDestination(Path.of(args[3])) : null;
        if (report != null && (report.startsWith(input) || report.startsWith(output)))
            throw new IllegalArgumentException("Report must be outside input and output class directories");
        if (args.length > 4) for (String id : args[4].split(","))
            if (!id.isEmpty() && !Set.of("JO001", "JO002", "JO003", "JO004", "JO005", "JO006", "JO007", "JO010", "JO101").contains(id))
                throw new IllegalArgumentException("Unknown JOpt rule: " + id);
        if (output.startsWith(input) || input.startsWith(output)) throw new IllegalArgumentException("Input and output directories must not overlap");
        if (Files.exists(output)) try (var files = Files.list(output)) {
            if (files.findAny().isPresent()) throw new IllegalArgumentException("Output directory must be empty: " + output);
        }
        OptimizationMode mode = args.length > 2 ? OptimizationMode.valueOf(args[2]) : OptimizationMode.SAFE;
        if (mode == OptimizationMode.EXPERIMENTAL) throw new IllegalArgumentException("No experimental transformations are registered");
        boolean enabled = mode == OptimizationMode.SAFE && !(args.length > 4 && Arrays.asList(args[4].split(",")).contains("JO101"));
        var optimizer = new IdentityOptimizer();
        var findings = new ArrayList<Finding>();
        int classes = 0;
        Files.createDirectories(output);
        try (var paths = Files.walk(input)) {
            for (Path source : paths.sorted().toList()) {
                if (Files.isSymbolicLink(source)) throw new IllegalArgumentException("Symbolic links are not accepted: " + source);
                if (!Files.isRegularFile(source)) continue;
                Path target = output.resolve(input.relativize(source));
                Files.createDirectories(target.getParent());
                byte[] bytes = Files.readAllBytes(source);
                if (source.toString().endsWith(".class")) {
                    classes++;
                    if (enabled) {
                        var result = optimizer.optimize(bytes);
                        bytes = result.bytecode();
                        for (var change : result.changes()) findings.add(new Finding(source.toUri().toString(), change.line(), "JO101", Strategy.BALANCED,
                            SafetyStatus.APPLIED, change.className() + "." + change.method() + ": removed integer identity opcode " + change.opcode(), "Operand evaluation preserved"));
                    }
                }
                Files.write(target, bytes, StandardOpenOption.CREATE_NEW);
            }
        }
        if (report != null) Reports.write(report, Reports.json(findings));
        System.out.println("JOpt bytecode report: classes=" + classes + ", mode=" + mode + ", applied=" + findings.size());
    }
}
