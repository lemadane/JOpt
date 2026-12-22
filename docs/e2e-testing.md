# End-to-end testing

Run the complete suite from the repository root:

```sh
python3 scripts/e2e_test.py
```

This builds the real artifacts, runs the unit tests, installs compiler tooling to
Maven Local, then exercises public interfaces in independent `javac`, `java`, Gradle
and Maven processes. It does not publish remotely. Tests run sequentially because
composite builds and toolchain variants share this checkout's generated directories.
No Python packages beyond the standard library are required.

Requirements: Python 3.10+, Maven, a JDK 21 or newer, and JDK 21 specifically for the
optional Vector API module. The wrapper supplies Gradle. Dependencies must already
be cached or Maven Central must be reachable. The test fixtures and work directories
must be in a checkout without spaces; a separate disposable consumer explicitly tests
space-containing paths with compiler reporting disabled.

Select JDKs explicitly when validating compatibility:

```sh
python3 scripts/e2e_test.py --java-home /path/to/jdk-21
python3 scripts/e2e_test.py --java-home /path/to/jdk-25 --vector-java-home /path/to/jdk-21
```

The default uses `JAVA_HOME` or `java` on PATH. JDK 21 discovery also checks
`JAVA21_HOME`, setup-java's JDK 21 environment variables, SDKMAN and `/usr/lib/jvm`.
A required missing JDK fails setup; it does not silently skip SIMD tests. Gradle
receives both explicit installation paths. The Spring fixture is deliberately pinned
to Java 21; standalone/compiler/Maven and other Gradle consumers use the selected JDK.

## Coverage matrix

The suite contains 32 top-level cases: seven compiler, eight optimizer, four
runtime/profiler/SIMD, eleven build-tool/artifact cases, and two optional AI workflow cases. Each case may exercise
multiple configurations or inputs.

| Public surface | End-to-end evidence |
|---|---|
| Compiler installation | ServiceLoader activation through packaged compiler JARs; no activation when only on classpath |
| Every registered detector | Fixture triggers all IDs returned by the actual rule catalog; checks all eight wrapper types |
| Analysis reports | Parse JSON/SARIF, exact counts/statuses, source URIs/lines, ordering, determinism and Unicode/quoted paths |
| Modes and strategies | SAFE default; SAFE/ANALYZE/DISABLED bytecode equivalence in javac; all five strategies |
| Configuration controls | Global exclusions, class/method opt-outs, disabled rules, nested scope, IO and resolved same-named custom types |
| Compiler errors | Unknown/duplicate options, invalid modes/strategies/rules, unavailable EXPERIMENTAL, source errors, report write failures |
| Actual optimizer | Public distribution launcher; verifies all 19 supported identity opcodes are removed |
| Java behavior | 10,000 seeded inputs, overflow extremes, nulls, division, aliasing, array exceptions, volatile reads, constructor/resource effects, string/regex timing, floating-point values and contended synchronization |
| Exclusion boundary | Class/method controls; byte-identical excluded classes, nested/local/anonymous classes and retained lambda instructions |
| Optimizer modes | SAFE, unchanged ANALYZE/DISABLED copies, JO101 opt-out, report suppression and idempotence |
| Filesystem/invalid input | Missing/malformed inputs, empty/resources-only directories, whitespace paths, overlapping paths, symlinks, nonempty outputs and report overwrite protection |
| Final application artifact | `java -Xverify:all -jar` runs a transformed application without JOpt or ASM runtime dependencies; resources preserved |
| Runtime API | Standalone consumer of primitive storage, sequential/parallel sums, thresholds, bounds, overflow, interrupt flag and scalar multiply |
| SIMD | Separate JDK 21 consumer compares scalar/SIMD output including tails and special values; missing module fails visibly |
| JFR | Create a consented test recording, verify offline API and CLI event counts, invalid files and CLI usage |
| Gradle source sets | Main, test and custom source set; build/run/analysis/report tasks, transformation reports and resource/JAR contents |
| Gradle controls | enabled=false, per-rule exclusions, IO, report=false, paths with spaces, rejected flags and mixed-output rejection |
| Annotation processors | Real custom processor still generates and packages a class alongside JOpt |
| Spring/build state | Spring Boot 4.2.1 in SAFE/ANALYZE/DISABLED, configuration-cache reuse, up-to-date checks, build-cache restoration, removal of stale classes after source deletion |
| Maven | Clean/repeated builds, SAFE/ANALYZE/DISABLED copies, invalid mode failure, Surefire results and final JAR/resource execution |
| Publication artifacts | Sources/Javadoc JARs, Java 21 class-file versions, POM coordinates/license/SCM and runtime JAR contents |
| Benchmark command | JMH smoke run executes all four real variants and verifies transformed fixture bytes and complete result records |
| Optional AI workflow | Real javac report → offline review/patch → manual application in a disposable fixture → recompilation/execution; explanations for all eight rules |

The suite covers the implemented public use cases and documented rejection paths.
It is not proof of equivalence for every Java program or coverage of roadmap features
that do not exist yet. Source rewrites, general alias/escape proofs, JBorrow/Concur
adapters, hosted publication, native images, every framework version and other OSes
remain outside this test matrix. The JMH smoke check establishes that the benchmark
pipeline works; its short timings are not performance evidence. The reproducible
performance runs remain documented separately in [benchmarks.md](benchmarks.md).

## Results and debugging

Local validation on 2026-12-22 (Linux, Amazon Corretto), before adding the two AI
cases, completed with preparation enabled and no suite filter:

| Selected JDK | Passed | Failed | Skipped | E2E duration |
|---|---:|---:|---:|---:|
| 21.0.9 | 30 | 0 | 0 | 577 seconds |
| 25.0.2 | 30 | 0 | 0 | 602 seconds |

Both runs used JDK 21 for the optional SIMD module and the pinned Spring fixture.
Evidence directories are `java-21-20261222T091311680808Z` and
`java-25-20261222T092345769313Z` under `build/reports/e2e/`. These are local results;
the updated GitHub Actions workflow has not been run remotely in this session.

After adding AI assistance, focused `--suite ai` runs with preparation enabled passed
2/2 cases on each JDK (21.0.9 and 25.0.2), with no skips. Their evidence directories
are `java-21-20261222T100200912344Z` and `java-25-20261222T100348206122Z`.
All 17 separate offline Python contract tests also passed. These focused runs are
not a claim that the expanded 32-case suite was rerun in full.

Each invocation creates:

```text
build/reports/e2e/java-<version>-<UTC timestamp>/
  results.xml       # JUnit-compatible test outcomes and failure details
  summary.json      # Scope, JDKs, passed/failed/skipped counts, durations
  commands/         # Every subprocess command, exit code, stdout and stderr
build/e2e-work/java-<version>-<UTC timestamp>/
  ...               # Retained consumer sources, classes, reports and recordings
```

Tests assert exit codes, program results, class bytes and parsed reports. They do not
merely search build logs for `BUILD SUCCESSFUL`. Failures return a nonzero process
status and reference the relevant command log. Per-command timeouts prevent indefinite
waits. Symlink checks report a visible skip if the host cannot create symlinks; Linux
CI is expected to execute them. A failed preparation is recorded as an error in the
same report format. `./gradlew clean` removes this derived evidence.

Focused reruns are available after a successful preparation:

```sh
python3 scripts/e2e_test.py --skip-build --suite optimizer
python3 scripts/e2e_test.py --skip-build --suite build-tools --filter annotation_processors
python3 scripts/e2e_test.py --suite ai
python3 -m unittest discover -s scripts/tests -v
```

`--suite` can be repeated. Subset runs record their scope and must not be presented
as a full-suite pass. Do not use `--skip-build` after changing production sources or
switching toolchains without rebuilding. The normal command rebuilds prerequisites.
CI runs the full suite on Java 21 and 25 and uploads the reports and command logs.
It invokes Python directly rather than launching a nested root Gradle build from
inside a Gradle task.

The AI cases use saved model proposals and never contact a remote model. Separate
Python contract tests cover the Responses API through a loopback HTTP server and
require no API secrets. See [AI assistance](ai-assistance.md) for the workflow and limits.
