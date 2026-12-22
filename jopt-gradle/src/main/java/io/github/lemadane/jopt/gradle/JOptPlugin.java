package io.github.lemadane.jopt.gradle;
import org.gradle.api.*;
import org.gradle.api.plugins.JavaPluginExtension;
import org.gradle.api.tasks.compile.JavaCompile;
import java.util.*;
public final class JOptPlugin implements Plugin<Project> {
    private String toolVersion() {
        try (var input = JOptPlugin.class.getResourceAsStream("/jopt-tool-version.properties")) {
            if (input == null) throw new GradleException("Missing JOpt tooling version resource");
            var properties = new java.util.Properties(); properties.load(input);
            return java.util.Objects.requireNonNull(properties.getProperty("version"), "JOpt tool version");
        } catch (java.io.IOException e) { throw new GradleException("Cannot read JOpt tool version", e); }
    }
    public void apply(Project project) {
        String version = toolVersion();
        var extension = project.getExtensions().create("jopt", JOptExtension.class);
        var compiler = project.getConfigurations().create("joptCompiler");
        compiler.setCanBeConsumed(false);
        compiler.defaultDependencies(d -> d.add(project.getDependencies().create("io.github.lemadane:jopt-compiler:" + version)));
        var optimizer = project.getConfigurations().create("joptOptimizer");
        optimizer.setCanBeConsumed(false);
        optimizer.defaultDependencies(d -> d.add(project.getDependencies().create("io.github.lemadane:jopt-optimizer:" + version)));
        var analyze = project.getTasks().register("joptAnalyze", task -> { task.setGroup("verification"); task.setDescription("Compile and analyze all Java source sets without transforming them"); });
        project.getTasks().register("joptReport", task -> { task.setGroup("verification"); task.dependsOn(analyze); task.setDescription("Generate JOpt reports under build/reports/jopt"); });
        project.getPluginManager().withPlugin("java", ignored -> project.afterEvaluate(p -> {
            if (extension.getVectorization().get() || extension.getParallelization().get() || extension.getProfiling().get())
                throw new GradleException("Automatic vectorization, parallelization and profiling are not implemented; use explicit runtime APIs or offline JFR");
            String mode = extension.getEnabled().get() ? extension.getMode().get() : "DISABLED";
            if (!Set.of("SAFE", "ANALYZE", "DISABLED").contains(mode)) throw new GradleException("Unsupported JOpt mode: " + mode);
            String strategy = extension.getStrategy().get();
            if (!Set.of("AUTO", "CPU", "MEMORY", "BALANCED", "IO").contains(strategy)) throw new GradleException("Unknown JOpt strategy: " + strategy);
            var java = project.getExtensions().getByType(JavaPluginExtension.class);
            java.getSourceSets().all(source -> {
                var compile = project.getTasks().named(source.getCompileJavaTaskName(), JavaCompile.class);
                if (!mode.equals("DISABLED")) {
                    compile.configure(task -> {
                        task.getOptions().setAnnotationProcessorPath(project.files(task.getOptions().getAnnotationProcessorPath(), compiler));
                        task.getOptions().getCompilerArgumentProviders().add(new JOptArguments(mode, strategy, String.join(",", extension.getDisabledRules().get()),
                            extension.getReport().get() ? project.getLayout().getBuildDirectory().dir("reports/jopt/" + source.getName() + "/analysis").get().getAsFile() : null));
                        // Full compilation ensures reports describe the full source set after every source change.
                        task.getOptions().setIncremental(false);
                    });
                    var analysis = project.getTasks().register(source.getTaskName("joptAnalyze", "Java"), JavaCompile.class, task -> {
                        task.source(source.getAllJava()); task.setClasspath(source.getCompileClasspath());
                        task.getJavaCompiler().set(compile.get().getJavaCompiler());
                        task.getOptions().getRelease().set(compile.get().getOptions().getRelease());
                        task.getDestinationDirectory().set(project.getLayout().getBuildDirectory().dir("jopt-analysis/" + source.getName()));
                        task.getOptions().setAnnotationProcessorPath(project.files(compiler, source.getAnnotationProcessorPath()));
                        task.getOptions().getCompilerArgumentProviders().add(new JOptArguments("ANALYZE", strategy, String.join(",", extension.getDisabledRules().get()),
                            project.getLayout().getBuildDirectory().dir("reports/jopt/analyze-" + source.getName()).get().getAsFile()));
                    });
                    analyze.configure(t -> t.dependsOn(analysis));
                }
                if (mode.equals("SAFE") && !strategy.equals("IO")) {
                    var rawOutput = compile.get().getDestinationDirectory().get().getAsFile();
                    if (source.getOutput().getClassesDirs().getFiles().stream().anyMatch(file -> !file.equals(rawOutput)))
                        throw new GradleException("JOpt SAFE currently supports Java-only source sets; use ANALYZE for " + source.getName());
                    var transformed = project.getTasks().register(source.getTaskName("joptOptimize", "Classes"), OptimizeClasses.class, task -> {
                        task.dependsOn(compile);
                        task.getInputDirectory().set(compile.flatMap(JavaCompile::getDestinationDirectory));
                        task.getOutputDirectory().set(project.getLayout().getBuildDirectory().dir("jopt-classes/" + source.getName()));
                        if (extension.getReport().get()) task.getReportFile().set(project.getLayout().getBuildDirectory().file("reports/jopt/" + source.getName() + "/transformations.json"));
                        task.getToolClasspath().from(optimizer); task.getMode().set(mode); task.getDisabledRules().set(extension.getDisabledRules());
                    });
                    ((org.gradle.api.file.ConfigurableFileCollection) source.getOutput().getClassesDirs()).setFrom(transformed.flatMap(OptimizeClasses::getOutputDirectory));
                    ((org.gradle.api.file.ConfigurableFileCollection) source.getOutput().getClassesDirs()).builtBy(transformed);
                    project.getTasks().named(source.getClassesTaskName()).configure(task -> task.dependsOn(transformed));
                }
            });
        }));
    }
}
