# Architecture and safety boundary

## Modules

| Module | Responsibility | Third-party runtime dependencies |
|---|---|---|
| jopt-annotations | Strategies, modes and CLASS-retained controls | None |
| jopt-core | Rule contracts, immutable diagnostics, JSON/SARIF serialization | None; compiler context requires a JDK |
| jopt-compiler | Public javac plugin and recommendation rules | Core and annotations only |
| jopt-optimizer | Standalone bytecode transformation and CLI | ASM 9.9.1; build tool only |
| jopt-gradle | Compiler arguments, separate transformed outputs and reports | Gradle API; resolves tooling separately |
| jopt-runtime | Explicit primitive, scalar and bounded CPU APIs | None |
| jopt-profiler | Streaming offline JFR event counts | JDK JFR module only |
| jopt-vector | Optional JDK 21 incubator SIMD implementation | JDK incubator module; excluded by default |
| jopt-benchmarks | JMH and independently compiled comparison fixtures | JMH; benchmark only |
| jopt-examples | Runnable conventional Java example | Runtime module |

CPU and memory utilities are combined in `jopt-runtime`. Maven integration uses an
executable POM fixture rather than a redundant Maven-specific implementation module.

## Compiler analysis

`Plugin` registration uses `META-INF/services/com.sun.source.util.Plugin`.
`TaskListener` scans classes after attribution (`ANALYZE`). `Trees`, `TreePathScanner`
and `javax.lang.model` resolve actual owners and types; a user-defined StringBuffer
is not mistaken for `java.lang.StringBuffer`. There are no `com.sun.tools.javac`
internals or `--add-exports` requirements.

Rules share `OptimizationRule`, `OptimizationContext`, `OptimizationResult` and
`RuleDescriptor`. Descriptors declare preconditions, safety obligations, constructs,
benefits, risks, transformation availability and applicable strategies. Ordering is
fixed by ID. Trees are identity-deduplicated across class analysis events. Findings
sort by source URI, line and ID before serialization. Every opportunity is distinct
from an applied transformation.

Class/method statistics count visited attributed declarations, including constructors
and declarations whose annotations suppress findings; they are not a count of proven
optimizable methods. There are no estimated savings in these statistics.

This version provides AST and ancestor-loop analysis, not general CFG construction,
interprocedural data flow, alias proofs, ownership proofs or whole-program purity
verification. No recommendation is promoted to a rewrite on the strength of a name
or annotation alone. Missing proofs mean no transformation.

## Bytecode stage and JO101 proof boundary

The optimizer reads an ordinary class with ASM, walks methods once and recognizes
adjacent constant/operation pairs. Only pairs with equal input/output value semantics
for **every** int/long bit pattern are removed. The preceding expression remains,
including calls, null checks, volatile reads, allocations and possible exceptions.
The identities use Java's modulo arithmetic; floating-point identities do not share
this proof and are excluded.

Labels, frames and line nodes interrupt adjacency. No pair crosses a branch target,
handler boundary, frame or source-line node. Existing stack maps stay valid because
the net stack effect and resulting value type are unchanged at all retained boundaries.
Max stack remains a conservative upper bound. ASM's `BasicVerifier` checks rewritten
methods; differential tests also load classes and exercise the JVM verifier. This is
not a replacement for arbitrary external class-hierarchy verification.

There is one bounded pass, no reordering and no mutually interacting transformation
rules. A change record retains class, method descriptor, line and removed opcode.
Nested/local/anonymous classes are skipped conservatively because their enclosing
annotation policy may live in another class file. Synthetic/bridge methods are also
skipped, including generated lambda bodies. Both visible and invisible annotation
attributes are respected. Class-level opt-outs dominate method opt-ins.

The CLI never writes input classes. Outputs must be empty and outside the input tree.
Symlink entries are rejected. Errors fail the build visibly. A failure may leave a
partial output directory: delete that derived directory before retrying. Only a
successful task's output may be packaged. Reports are written via temporary files
and atomic replacement where supported.

## Semantic scope

The claim concerns ordinary Java language results, side effects, synchronization,
exception types, and evaluation ordering for supported valid class files. It does
not promise byte-for-byte class identity, identical instruction offsets, timing,
allocation profiling samples, debugger stepping, self-inspection of class bytes or
behavior of instrumentation dependent on exact bytecode. JVM agents and bytecode
consumers should validate their instrumentation pipeline with this stage or opt out.

Original line numbers, locals, frames and handlers are retained where ASM supports
them. Unknown third-party attributes and class files beyond ASM's supported version
need separate validation. Signed JARs must not be rewritten in place; the tool only
accepts class directories before packaging/signing. No JVM changes, forced GC,
Unsafe, native memory or hidden runtime caches are used.

## Build correctness

Gradle compiles into its ordinary output and transforms into `build/jopt-classes`.
Java source-set class outputs point to the transformed task, so tests and JARs use
its outputs. Resource outputs remain separate. Missing source output becomes an
empty transformed directory, preventing stale class packaging.

The transformation task tracks input files, tooling classpath, mode and rule settings.
Compiler argument providers declare settings and report outputs. Analysis reporting
requires complete source-set coverage, so javac incremental compilation is explicitly
disabled while analysis is enabled. Whole-task up-to-date checks, build-cache reuse
and configuration-cache reuse are tested. Reports use distinct output directories to
avoid cross-task output ownership. Diagnostics contain absolute source URIs: cached
reports restored on a different checkout can retain the producer's paths. Compile
and transform correctness is unaffected; use fresh reports for portable source links.

Gradle mixed Java/Kotlin/Groovy source-set output replacement is not supported in this
release. Use ANALYZE or a separate CLI stage for such builds.
