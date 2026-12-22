# Build and compiler integration

## Compiler plugin

Place `jopt-compiler`, `jopt-core` and `jopt-annotations` JARs on javac's compiler
classpath or annotation processor path. `-Xplugin:JOpt` activates the ServiceLoader
plugin. Its presence alone does not auto-enable it. Application runtime classpaths
do not need compiler tooling.

```sh
javac -cp "$JOPT_COMPILER_CP" \
  '-Xplugin:JOpt mode=ANALYZE strategy=BALANCED disable=JO004 json=build/analysis.json sarif=build/analysis.sarif summary=build/summary.txt' \
  -d build/raw Main.java
```

Recognized keys: `mode`, `strategy`, comma-separated `disable`, `json`, `sarif`,
`summary`. Unknown keys, duplicate keys, unknown global rule IDs and unavailable
EXPERIMENTAL mode fail visibly. Rule IDs in annotations must be spelled correctly;
unknown annotation IDs currently have no effect. javac splits plugin arguments on
whitespace, so report paths must not contain whitespace. The Gradle integration
fails clearly for such paths; use `report=false` or a checkout without spaces.

The analysis plugin deliberately never claims to transform code. To transform,
run the optimizer distribution's launcher on the resulting class directory before
packaging. CLI arguments are `INPUT OUTPUT [MODE] [REPORT.json|-] [disabled IDs]`.
`ANALYZE` and `DISABLED` copy class bytes unchanged; the CLI does not run source
analysis. `-` suppresses the JSON report. Report destinations must be outside both class directories. EXPERIMENTAL is unavailable.

## Gradle

In this repository, `./gradlew joptAnalyze joptReport` analyzes the bundled example
and writes `jopt-examples/build/reports/jopt`. Consumer plugin tasks analyze the
consumer's own source sets as described below.

See the root README for local composite installation. After publication the intended
plugin ID is `io.github.lemadane.jopt`; no remote plugin version is available yet.
The plugin resolves two independent tool configurations, `joptCompiler` and
`joptOptimizer`. They do not extend application implementation/runtime configurations.
Annotation processors already configured for Java compilation are retained.

Supported tasks:

* `build`: analysis during javac and SAFE transformations before tests/JAR creation.
* `joptAnalyze`: separate full compilation of every Java source set in ANALYZE mode.
* `joptReport`: depends on `joptAnalyze` and writes its reports.
* Root JOpt repository `joptBenchmark`: runs the repository's JMH suite. The consumer
  plugin does not invent a benchmark task when the application has no JMH benchmarks.

`report=false` suppresses normal build JSON reports, but explicit `joptAnalyze` /
`joptReport` still request analysis reports. DISABLED mode adds no analysis/rewrite
tasks to compilation; explicit analysis tasks do no work when the plugin is disabled.
SAFE and ANALYZE disable javac incremental compilation for report completeness.
Configuration/build caching and up-to-date checks remain available. Java-only source
sets are supported; mixed-language output directories are outside the current scope.
The separate analysis tasks copy the Java toolchain and release setting, but do not
clone every custom javac flag: unusual compiler configurations should use the normal
build's reports or configure those analysis tasks explicitly.

## Maven

A working Maven integration is supplied at
[`integration-tests/maven/pom.xml`](../integration-tests/maven/pom.xml).
It uses standard Maven plugins rather than a new JOpt Mojo. Install the unpublished
tools locally before executing it:

```sh
./gradlew :jopt-annotations:publishToMavenLocal :jopt-core:publishToMavenLocal \
  :jopt-compiler:publishToMavenLocal :jopt-optimizer:publishToMavenLocal
mvn -B -f integration-tests/maven/pom.xml clean verify
mvn -B -f integration-tests/maven/pom.xml verify
```

The fixture accepts `-Djopt.mode=SAFE`, `ANALYZE` or `DISABLED`; EXPERIMENTAL
fails visibly. The full external-consumer suite is `python3 scripts/e2e_test.py`;
see [the E2E matrix](e2e-testing.md).

The compiler plugin loads JOpt through `annotationProcessorPaths`. The process-classes
phase clears its derived output then invokes the optimizer through exec-maven-plugin's
own dependencies. Surefire and the JAR plugin explicitly consume `target/jopt-classes`.
Raw compiler output is retained for incremental javac. Test compilation still sees
ordinary signatures; runtime tests verify they execute the transformed output.
Normal resources copied to the raw output are preserved by the CLI. Custom packaging,
WAR/EAR and arbitrary Maven lifecycle plugins need equivalent output configuration.
This fixture does not constitute a dedicated Maven plugin release.

## Spring Boot

[`integration-tests/gradle`](../integration-tests/gradle) is a real Spring Boot 4.2.1
application/context smoke test. It creates a bean from a transformed method, checks
behavior and checks the loaded class directory in SAFE, ANALYZE and DISABLED modes.
Spring dependencies exist only in this test fixture. They are not JOpt dependencies.
No Spring runtime instrumentation is performed. The test does not claim coverage of
every Boot packaging plugin, AOT mode, native image configuration or framework version.

```sh
python3 scripts/integration-test.py
```

This also verifies `javap` output, configuration-cache reuse, up-to-date tasks,
build-cache restoration and removal of transformed classes after all sources vanish.
Run build/toolchain variants sequentially in the same checkout: their generated
class directories are shared.
