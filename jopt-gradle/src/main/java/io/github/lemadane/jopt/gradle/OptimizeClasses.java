package io.github.lemadane.jopt.gradle;
import org.gradle.api.DefaultTask;
import org.gradle.api.file.*;
import org.gradle.api.provider.*;
import org.gradle.api.tasks.*;
import org.gradle.process.ExecOperations;
import org.gradle.api.file.FileSystemOperations;
import javax.inject.Inject;
/** Separate outputs keep raw compiler classes and incremental compilation intact. */
@CacheableTask
public abstract class OptimizeClasses extends DefaultTask {
    @InputFiles @PathSensitive(PathSensitivity.RELATIVE) public abstract DirectoryProperty getInputDirectory();
    @OutputDirectory public abstract DirectoryProperty getOutputDirectory();
    @Optional @OutputFile public abstract RegularFileProperty getReportFile();
    @Classpath public abstract ConfigurableFileCollection getToolClasspath();
    @Input public abstract Property<String> getMode();
    @Input public abstract ListProperty<String> getDisabledRules();
    @Inject protected abstract ExecOperations getExecOperations();
    @Inject protected abstract FileSystemOperations getFileSystemOperations();
    @TaskAction public void optimize() {
        getFileSystemOperations().delete(spec -> spec.delete(getOutputDirectory()));
        if (!getInputDirectory().get().getAsFile().isDirectory()) {
            try {
                java.nio.file.Files.createDirectories(getOutputDirectory().get().getAsFile().toPath());
                if (getReportFile().isPresent()) {
                    var report = getReportFile().get().getAsFile().toPath();
                    java.nio.file.Files.createDirectories(report.getParent());
                    java.nio.file.Files.writeString(report, "[]\n");
                }
            } catch (java.io.IOException e) { throw new org.gradle.api.GradleException("Cannot create empty JOpt output", e); }
            return;
        }
        getExecOperations().javaexec(spec -> {
            spec.setClasspath(getToolClasspath());
            spec.getMainClass().set("io.github.lemadane.jopt.optimizer.OptimizerCli");
            spec.args(getInputDirectory().get().getAsFile().getAbsolutePath(), getOutputDirectory().get().getAsFile().getAbsolutePath(),
                getMode().get(), (getReportFile().isPresent() ? getReportFile().get().getAsFile().getAbsolutePath() : "-"), String.join(",", getDisabledRules().get()));
        }).assertNormalExitValue();
    }
}
