# Contributing

Use JDK 21 and the checked-in wrapper. Run `./gradlew build`,
`./gradlew build -PjavaVersion=25` and `python3 scripts/integration-test.py` sequentially.
Run `python3 scripts/e2e_test.py` for the full external-consumer suite, including Maven.
Run `python3 -m unittest discover -s scripts/tests -v` for the optional AI workflow's
offline contracts. The E2E runner also includes `--suite ai`; neither needs API credentials.
See docs/e2e-testing.md for coverage, JDK selection and focused reruns. Optional SIMD uses
`./gradlew -PexperimentalVector :jopt-vector:build`.

For each rule, provide a stable ID, descriptor, supported constructs, complete
preconditions, explicit unknown cases, before/after behavior and counterexamples.
Do not turn an opportunity into an applied transformation without equivalence evidence.
Test boundaries, exceptional paths, nulls, overflow, floating point, effects and
annotation exclusions. Include differential randomized tests and verify generated
classes under `-Xverify:all` for new bytecode patterns. Never suppress a failing verifier.

Avoid compiler-internal APIs and mandatory runtime dependencies. Keep ASM in tooling.
Do not parallelize reductions without a valid algebra and explicit concurrency consent.
Do not use forced GC as an optimization or silently trust ownership annotations.

Benchmark with JMH forks, warmup, returned results and equivalent input. Record the
hardware, JVM, GC, flags, raw measurements and limitations. Separate steady-state
latency from compilation/startup costs. A faster-looking sample is not a demonstrated
improvement when variance or methodology explains it.

Dependency changes require reviewing upstream sources and updating
`gradle/verification-metadata.xml` deliberately with `--write-verification-metadata sha256`.
Checksums generated during development establish a reviewed baseline, not independent
proof of upstream provenance. Do not commit credentials, recording data or build output.
