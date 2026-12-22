# JOpt

**Write normal Java. Compile smarter. Run efficiently.**

JOpt is a Java 21+ compiler analysis plugin and a separate, conservative build-time
bytecode optimizer. It complements javac and HotSpot; it does not replace the JVM,
JIT, garbage collector, or application concurrency framework.

This is an initial **0.1.0-SNAPSHOT engineering release**, not a completed general-purpose
optimizer. Eight symbol-aware rules produce recommendations. One narrowly scoped
integer identity rule transforms bytecode. Boxing removal, loop string rewriting,
regex caching, allocation elimination and loop fusion are **not implemented**.
See the [rule catalog](docs/rules.md) before enabling it in a production build.

## Build and test

Install a JDK 21 and run Gradle with JDK 21 or newer. Gradle toolchains must be able
to locate JDK 21; this build does not silently download a JDK.

```sh
./gradlew build
./gradlew :jopt-examples:run
./gradlew joptAnalyze joptReport
./gradlew build -PjavaVersion=25
python3 scripts/integration-test.py
python3 scripts/e2e_test.py # full CLI, runtime and build-tool end-to-end suite
```

The root analysis/report tasks analyze the bundled example; a consuming application
gets its own source-set tasks from the Gradle plugin.

The wrapper pins Gradle 9.2.1 and verifies the distribution checksum. Source and
class-file compatibility target Java 21. Validation covers JDK 21 and 25; later
JDK/compiler and class-file versions require validation and potentially an ASM update.

## What it does

* **Analysis:** resolved javac symbols identify wrapper locals, loop concatenation,
  selected constant-argument Math calls, capacity candidates, regex compilation,
  StringBuffer allocations, allocations in loops and map lookup candidates.
* **SAFE transformation:** removes adjacent integer/long identity instructions, such
  as `x + 0` and `x * 1`, without removing evaluation of `x`. Floating-point code is
  untouched. It preserves stack frames, exception handlers and debug metadata.
* **Controls:** `@Optimize`, `@NoOptimize`, strategies, modes and disabled rule IDs.
* **Reports:** source locations, stable IDs, status, JSON, SARIF and textual statistics.
  The javac plugin reports zero transformations; the bytecode stage reports actual changes.
* **Explicit runtime tools:** primitive `IntArrayList`, bounded `JOpt.parallelSum`,
  scalar `JOptVector.multiply`, plus a separately enabled experimental SIMD module.
* **Profiling:** offline JFR event counts, with no recording enabled automatically.
* **Optional AI assistance:** explain compiler findings and propose source patches
  through a separate developer CLI. Suggestions require review; no changes are applied automatically.

There are no third-party dependencies in the annotation/runtime/profiler modules.
ASM belongs to build tooling only. Merely using the javac plugin adds no application
runtime code. No resource-allocation or speedup claims follow from a diagnostic.

## Optional AI-assisted review

Start with [AI.md](AI.md) for project context, the review workflow, and guidance for
AI assistants working with JOpt.

Use Python 3.10+ to prepare a local bundle from a compiler JSON report:

```sh
./gradlew joptReport
python3 scripts/jopt_ai.py prepare --project . \
  --report jopt-examples/build/reports/jopt/analysis.json \
  --output build/ai-bundle.json
```

Inspect the bundle: it contains the findings and **complete referenced Java files**.
Preparation makes no network request. To request explanations and proposed edits,
set `OPENAI_API_KEY` and `JOPT_AI_MODEL` in your environment, then run:

```sh
python3 scripts/jopt_ai.py suggest --bundle build/ai-bundle.json --output build/ai-review
python3 scripts/jopt_ai.py check --bundle build/ai-bundle.json --project .
git apply --check build/ai-review/changes.patch
```

`suggest` sends the selected bundle to the OpenAI Responses API by default and writes
`review.md`, `suggestions.json`, and `changes.patch`. It never applies the patch or
executes model-suggested commands. An explanation may propose no edit; in that case
the patch is empty and the `git apply` check is unnecessary. Review any proposed
changes, then run application tests and representative benchmarks before accepting them.
AI is optional, separate from builds and application runtime, and does not certify
correctness or speedups. [Setup, offline use, limits, and validation](docs/ai-assistance.md).

## Gradle integration

Artifacts have **not been published**. In a consuming project's `settings.gradle`,
use a local composite checkout until publication:

```groovy
pluginManagement { includeBuild('/path/to/JOpt') }
includeBuild('/path/to/JOpt') // substitute tool artifacts as well as the plugin
```

```groovy
plugins {
    id 'java'
    id 'io.github.lemadane.jopt'
}
repositories { mavenCentral() }
dependencies { compileOnly 'io.github.lemadane:jopt-annotations:0.1.0-SNAPSHOT' }
jopt {
    enabled = true
    mode = 'SAFE'
    strategy = 'BALANCED'
    report = true
    disabledRules = [] // e.g. ['JO001', 'JO101']
    vectorization = false
    parallelization = false
    profiling = false
}
```

`build` analyzes and optimizes Java source sets. `joptAnalyze` compiles into separate
analysis directories; `joptReport` generates reports under `build/reports/jopt`.
The last three switches reject `true` because automatic versions are unsupported.
Explicit runtime APIs remain available. This plugin currently supports Java-only
source sets; see [integration details](docs/integration.md).

## Compiler and command-line use

```sh
./gradlew :jopt-optimizer:installDist :jopt-compiler:jar
mkdir -p build/demo-raw
CP="jopt-compiler/build/libs/jopt-compiler-0.1.0-SNAPSHOT.jar:jopt-core/build/libs/jopt-core-0.1.0-SNAPSHOT.jar:jopt-annotations/build/libs/jopt-annotations-0.1.0-SNAPSHOT.jar"
javac -cp "$CP" '-Xplugin:JOpt mode=SAFE' -d build/demo-raw Main.java
jopt-optimizer/build/install/jopt-optimizer/bin/jopt-optimizer \
  build/demo-raw build/demo-optimized SAFE build/demo-transformations.json
java -Xverify:all -cp build/demo-optimized Main
```

The optimizer output directory must be empty and disjoint from the input. On Windows,
use `;` in the compiler classpath and the generated `.bat` launcher. Include normal
application dependencies in the compiler/runtime classpaths as needed.

## Controls

```java
import io.github.lemadane.jopt.*;

@Optimize(Strategy.CPU)
class Calculation {
    @Optimize(disabledRules = {"JO001"})
    long calculate(long value) { return value + 0L; }

    @NoOptimize
    long unchanged(long value) { return value + 0L; }
}
```

Annotations are optional and retained in class files. Class opt-outs dominate method
settings; disabling a rule at either scope excludes it. `SAFE` is the default;
`ANALYZE` changes no compiled behavior; `DISABLED` skips analysis and rewriting.
`EXPERIMENTAL` currently rejects activation: there are no registered experimental
compiler transformations. The separate SIMD API has its own explicit module opt-in.

## Documentation

* [Architecture and safety boundary](docs/architecture.md)
* [Rule catalog and before/after examples](docs/rules.md)
* [Gradle, Maven, Spring Boot and CLI integration](docs/integration.md)
* [Runtime utilities, SIMD and JFR](docs/runtime.md)
* [Benchmark methodology and measured results](docs/benchmarks.md)
* [End-to-end test coverage and running instructions](docs/e2e-testing.md)
* [Optional AI explanations and patch proposals](docs/ai-assistance.md)
* [Validation and implementation report](docs/implementation-report.md)
* [Roadmap and ecosystem boundaries](docs/roadmap.md)
* [Publication preparation](docs/releases.md)

Licensed under [Apache License 2.0](LICENSE).
