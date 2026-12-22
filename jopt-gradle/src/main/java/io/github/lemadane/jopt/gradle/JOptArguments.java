package io.github.lemadane.jopt.gradle;
import org.gradle.api.tasks.*;
import org.gradle.process.CommandLineArgumentProvider;
import java.io.File;
import java.util.*;
/** Serializable compiler arguments with explicit cache inputs and report outputs. */
public final class JOptArguments implements CommandLineArgumentProvider, java.io.Serializable {
    private final String mode, strategy, disabled;
    private final File reports;
    public JOptArguments(String mode, String strategy, String disabled, File reports) {
        this.mode = mode; this.strategy = strategy; this.disabled = disabled; this.reports = reports;
    }
    @Input public String getMode() { return mode; }
    @Input public String getStrategy() { return strategy; }
    @Input public String getDisabled() { return disabled; }
    @org.gradle.api.tasks.Optional @OutputDirectory public File getReports() { return reports; }
    public Iterable<String> asArguments() {
        if (mode.equals("DISABLED")) return List.of();
        String arg = "-Xplugin:JOpt mode=" + mode + " strategy=" + strategy + " disable=" + disabled;
        if (reports != null) {
            // javac splits plugin arguments on whitespace; fail visibly instead of truncating a path.
            if (reports.getAbsolutePath().chars().anyMatch(Character::isWhitespace)) throw new IllegalArgumentException("JOpt javac report directory cannot contain whitespace; set report=false");
            arg += " json=" + new File(reports, "analysis.json") + " sarif=" + new File(reports, "analysis.sarif") + " summary=" + new File(reports, "summary.txt");
        }
        return List.of(arg);
    }
}
