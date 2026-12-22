# Explicit runtime APIs and profiling

The compiler never inserts these APIs automatically. Their execution/concurrency and
representation changes require the developer to call them explicitly.

## CPU and primitive storage

```java
long sum = JOpt.sum(values);
long parallel = JOpt.parallelSum(values, 4, 262_144);
var ids = new IntArrayList(128);
ids.add(42);
int first = ids.get(0);
double[] products = JOptVector.multiply(a, b);
```

`parallelSum` partitions a long array into contiguous ranges with at most the selected
number of fixed CPU workers (1..256). Small inputs and parallelism=1 run sequentially.
The default uses at most 32 or available processors, whichever is lower. Each call
owns/closes its executor; repeated small calls can cost more than a scalar loop.
Long addition is associative modulo 2^64; the reduction therefore preserves overflow
results. The array must not be mutated concurrently. Interruption restores the
interrupt flag and fails visibly; executor close waits for started work to terminate.
No virtual threads are used for CPU summation.

`IntArrayList` explicitly stores ints in a contiguous array, grows geometrically,
checks logical index bounds and returns defensive copies from `toArray`. It is not
thread-safe and does not implement the object identity/null semantics of `List<Integer>`.
`clear` retains capacity; applications control the list's lifetime. No object pooling
or deterministic heap destruction is promised. SoA layouts can be built explicitly
with primitive arrays; JOpt does not replace public object models automatically.

`JOptVector.multiply` is a conventional scalar baseline with equal-length validation,
a newly allocated result and no input mutation. Multiplication remains elementwise;
there is no reduction reordering or fused multiply-add.

## Experimental Vector API module

```sh
./gradlew -PexperimentalVector :jopt-vector:build
```

Opt-in artifact `jopt-vector` exports `io.github.lemadane.jopt.vector.JOptSimd.multiply`.
Compile and execute consumers with JDK 21 and `--add-modules jdk.incubator.vector`.
It uses preferred vector species and a scalar tail; short arrays naturally use the
scalar path. No incubator flags or module are needed by the normal build.

The vector module is pinned to JDK 21 because incubator ABI compatibility across
JDK releases is not promised. Hardware instruction availability and profitability
are delegated to the JVM; no claim that explicit SIMD is faster is made. The module
has scalar-equivalence tests for random bit patterns, infinities, signed zero, NaNs
and non-vector-aligned lengths. NaN payload bits are not promised across SIMD hardware
(the comparison canonicalizes NaNs); ordinary numerical NaN behavior is preserved.
There is no relaxed floating-point mode, cross-element reordering or parallel reduction.

## Virtual threads and Concur

For independent blocking I/O on Java 21, an application can explicitly use
`Executors.newVirtualThreadPerTaskExecutor()` or delegate lifecycle management to
Concur. JOpt does not add a duplicate executor framework or convert CPU work into
virtual-thread work. Concur integration is currently a design boundary, not a shipped
adapter. CPU utilities remain independent of Concur.

## JFR

Record only with developer consent, for example using standard JVM startup recording:

```sh
java -XX:StartFlightRecording=filename=app.jfr,duration=30s,settings=profile -jar app.jar
java -cp jopt-profiler/build/libs/jopt-profiler-0.1.0-SNAPSHOT.jar \
  io.github.lemadane.jopt.profiler.JfrSummary app.jfr
```

The utility streams existing events and returns a sorted event-name/count map; it
never starts a recording. JFR recordings may contain sensitive application data and
should be handled by the application's own data policies. Event counts are not CPU
seconds, allocation bytes or retained heap measurements. CPU hotspot attribution,
allocation weighting, contention attribution and profile-guided compiler changes
are not implemented. Use JDK Mission Control or established tooling for those analyses.
