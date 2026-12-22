# Benchmark methodology and measured results

## Result

**No steady-state performance improvement was demonstrated for JO101.** The safe
integer identity pass removes two bytecode operations from the benchmark loop, but
its timings do not beat baseline with convincing evidence. This is consistent with
HotSpot eliminating the same work. These measurements do not establish an allocation
or GC CPU reduction and do not justify enabling JOpt solely for this workload.

## Workload and actual run

Run date: 2026-12-22. Intel Core i7-10710U (6 cores / 12 logical CPUs), Linux x86_64,
Amazon Corretto OpenJDK 21.0.9+10-LTS, JMH 1.37. One thread, 1024 seeded random longs,
returned sum consumed by JMH. Inputs include normal modulo-overflow behavior.
No special JIT-disabling options. Fixed 256 MiB initial/max heap.

Each variant has **2 independent JVM forks**, 3 one-second warmups and 5 one-second
measurements per fork. GC profiler enabled. G1 is the default collector for this JVM;
Generational ZGC uses `-XX:+UseZGC -XX:+ZGenerational`. Each operation traverses the
entire 1024-element array; reported ns/op is not per array element.

Baseline, ANALYZE and SAFE fixtures use the same source expression in separate packages.
The ANALYZE fixture genuinely compiles with the plugin. The SAFE fixture genuinely
passes through the bytecode stage; `javap` records confirm `ladd`/`lmul` identities were
removed. The manual implementation expresses the simple sum directly. Fixture methods
can be inlined by HotSpot normally. Analysis is a build-time activity, so its runtime
variant is expected to behave like baseline.

| Collector | Variant | Mean ± JMH error (ns/op) | Allocated B/op |
|---|---|---:|---:|
| G1 | analysisOnly | 311.975 ± 35.829 | 0.0021 |
| G1 | baseline | 303.076 ± 4.154 | 0.0021 |
| G1 | manual | 301.145 ± 1.989 | 0.0021 |
| G1 | safe | 307.652 ± 14.271 | 0.0021 |
| ZGC | analysisOnly | 338.198 ± 95.262 | 0.0036 |
| ZGC | baseline | 353.530 ± 79.514 | 0.0037 |
| ZGC | manual | 334.697 ± 58.337 | 0.0036 |
| ZGC | safe | 368.977 ± 35.123 | 0.0039 |

Errors are the JMH-reported confidence interval half-widths, not standard deviations.
All measurements reported approximately zero GC events. Tiny nonzero allocation
figures are profiler/harness background at this timescale, not demonstrated per-call
application allocation. GC CPU time is not inferred from event counts.

Raw evidence: [G1 JSON](benchmarks/g1.json), [Generational ZGC JSON](benchmarks/zgc.json).
Before/after bytecode: [original](validation/before-bytecode.txt),
[transformed](validation/after-bytecode.txt).

## Reproduce

```sh
./gradlew :jopt-benchmarks:jmh \
  '-PjmhArgs=.* -f 2 -wi 3 -i 5 -w 1s -r 1s -prof gc -rf json -rff ../docs/benchmarks/g1.json'
./gradlew :jopt-benchmarks:jmh -Pzgc \
  '-PjmhArgs=.* -f 2 -wi 3 -i 5 -w 1s -r 1s -prof gc -rf json -rff ../docs/benchmarks/zgc.json'
```

The task uses `-foe true` to fail on any fork error. Run builds and benchmarks
sequentially in a checkout: toolchain variants overwrite shared fixture outputs.
A preliminary run that overlapped builds had a failed fork and was discarded; only
complete reruns with both forks for all four variants are retained here.

## Limits and unmeasured targets

This was a shared development laptop with frequency scaling, not an isolated fixed-
frequency benchmark host. **A Dynatrace OneAgent native agent was injected by the host
and inherited by all benchmark forks**, as recorded in raw `jvmArgs`. It can influence
JIT, timing and allocation measurements. Final runs had no concurrent JOpt build jobs,
but unrelated host activity was not controlled. ZGC variance is substantial. Treat
these as preliminary reproducibility evidence, not release-grade performance claims.

No allocation-heavy source rewrite is implemented, so no 20–30% allocation or 10–20%
GC CPU reduction is reported. CPU cycles, process CPU time, peak/retained heap, startup
latency, compilation overhead, SIMD speedups and JBorrow combinations were not measured.
Average elapsed time and GC-profiler allocation metrics must not be relabeled as those
quantities. Larger representative application benchmarks and clean-host runs are needed
before pursuing a performance release.

Method references: [OpenJDK JMH](https://github.com/openjdk/jmh),
[Gradle Java compatibility](https://docs.gradle.org/9.2.1/userguide/compatibility.html),
[ASM version history](https://asm.ow2.io/versions.html).
