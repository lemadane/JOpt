# JOpt implementation and validation report

## Delivered scope

The initially empty workspace now contains a Java 21 multi-module Gradle project
with an optional JDK 21 SIMD module. This is a tested initial engineering release,
not completion of the full optimization research roadmap or a production certification.

Implemented:

* CLASS-retained `Optimize` and `NoOptimize`, five strategies and four mode values.
* ServiceLoader javac plugin using supported attributed-tree/symbol interfaces.
* Reusable rule/diagnostic contracts and eight deterministic recommendation rules.
* A separate ASM bytecode stage applying JO101 integer/long right identities.
* Annotation opt-outs, disabled IDs, conservative exclusion of nested/synthetic code,
  finite transformation passes, verification and per-change records.
* JSON, SARIF and textual compilation reports with actual counts and explicit statuses.
* Gradle plugin with separate transformed outputs, analysis/report tasks, tracked
  inputs and safe handling of deleted sources. Maven and Spring Boot fixtures.
* Primitive int storage, explicit bounded long summation, scalar elementwise multiply,
  optional JDK 21 Vector API multiply and offline JFR event counts.
* JMH baseline, analysis-only, genuinely transformed and manual comparison fixtures.
* Apache 2.0 license, documentation, wrapper/distribution checksum, dependency checksum
  metadata, sources/Javadoc JARs, POMs, signing hooks, CI and publication preparation.

The CPU/memory utilities are combined into `jopt-runtime`; there is no redundant
Maven Mojo module. JBorrow and Concur integration are documented boundaries, not
unverified third-party adapters. Nothing was remotely published or released.

## Expanded end-to-end coverage

A subsequent E2E suite now exercises packaged artifacts and independent consumer
processes across compiler, optimizer, runtime, SIMD, JFR, Gradle, Maven, Spring and
benchmark entry points. See [the test matrix](e2e-testing.md) and the generated
`build/reports/e2e` XML/JSON evidence. The initial unit-test counts below are separate
from these E2E cases.

## Verification performed

| Check | Result / scope |
|---|---|
| `./gradlew build` on JDK 21 | Passed; release-21 class files |
| `./gradlew build -PjavaVersion=25` | Passed; compiler and tests on JDK 25, release-21 output |
| Optional `-PexperimentalVector` build | Passed on JDK 21 with isolated incubator flags |
| Automated tests | 18 core/compiler/optimizer/runtime/profiler tests; 1 additional SIMD test |
| Randomized equivalence | 10,000 int/long inputs across five methods, including overflow extremes |
| Exception/effect regressions | Null unboxing, division exceptions, array exceptions, aliased arrays and constructor effects |
| Floating point | No floating-point bytecode rewrites; scalar/SIMD special values and tails tested |
| Synchronization | Monitor flag retained; 8 contending tasks produce exactly 8,000 synchronized updates |
| Bytecode | ASM verification, JVM `-Xverify:all`, class loading, idempotence and preserved line metadata |
| Opt-outs | Class/method annotations, disabled rules, unrelated same-named types and IO strategy |
| Filesystem boundary | Input/output overlap, symlink-parent overlap and report-overwrite rejection |
| Gradle integration | SAFE/ANALYZE/DISABLED, real Spring context, transformed runtime classes, JAR build |
| Build state | Configuration-cache reuse, up-to-date tasks, build-cache restoration and deleted-source cleanup |
| Maven integration | Clean and repeated `verify`; tests load transformed output; JAR packaging succeeds |
| Publication preparation | Local Maven installation, plugin markers, sources/Javadocs and generated POMs validated |
| Benchmarks | Complete G1 and Generational ZGC JMH runs, 2 forks × 5 measurements per variant |

Spring interoperability initially passed on 3.4.1 and the retained fixture is updated
to 4.2.1. The fixture does not cover every Boot AOT/native-image or packaging path.
Tests live in the module test source sets and `integration-tests`; repeatable Gradle
checks are in `scripts/integration-test.py`. XML/HTML test reports are under each
module's ignored `build/test-results` and `build/reports` directories.

## Performance finding

No steady-state improvement was demonstrated by the identity-arithmetic benchmark.
G1 baseline: 303.076 ± 4.154 ns/op; SAFE: 307.652 ± 14.271 ns/op. ZGC baseline:
353.530 ± 79.514 ns/op; SAFE: 368.977 ± 35.123 ns/op. Uncertainty intervals overlap.
The workload has effectively zero allocation and recorded approximately zero GC events.
No CPU-cycle, retained-memory, compilation-overhead or GC-CPU reduction claim is made.

The host injects Dynatrace OneAgent into the JVMs and has uncontrolled frequency/host
activity. This is preliminary evidence, not an isolated performance lab. Raw results,
methodology and all limitations are in [benchmarks.md](benchmarks.md). The two removed
bytecode identities are visible in [before](validation/before-bytecode.txt) and
[after](validation/after-bytecode.txt) dumps.

## Remaining work and release limits

General CFG/data-flow/alias/escape/purity analyses, primitive-local source rewrites,
loop concatenation rewrites, size inference, regex caching, dead allocation removal,
loop fusion and lock elimination are **not implemented**. Their missing proofs are
explicit in [rules.md](rules.md) and [roadmap.md](roadmap.md). No placeholders pretend
to implement them. No whole-program ownership facts are consumed.

The default Gradle plugin supports Java-only source sets and disables javac incremental
compilation for complete reports; whole-task caching works. Mixed source-set output
is rejected in SAFE mode. Compiler report paths cannot contain whitespace. Cached
report URIs can refer to the producing checkout. The SIMD module is JDK-21-specific.
Neither newer arbitrary class-file versions nor exact bytecode introspection semantics
are guaranteed. The optimizer only consumes class directories, not signed JARs.

GitHub CI workflows and hosted publication endpoints were prepared but cannot be
claimed to have run remotely. Dependency verification and dependency-review automation
are configured; this is not a complete vulnerability audit. SCM ownership and repository
credentials must be confirmed before any authorized publication. There is no promise
of 20–30% allocation reduction, 10–20% GC CPU reduction, or cross-language superiority.
