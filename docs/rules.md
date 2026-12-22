# Optimization rule catalog

A recommendation is a review prompt, not proof that code is inefficient. Profile
representative workloads before changing it. CPU, MEMORY, AUTO and BALANCED currently
share the same conservative rule set; IO suppresses these CPU/memory recommendations
and the Gradle rewriting stage. Strategies are not separate tuning algorithms.

| ID | Implemented detection or transformation | Status | Missing proof / limitation |
|---|---|---|---|
| JO001 | Local variable whose resolved type is one of eight Java wrappers | Recommendation | Does not establish unnecessary boxing, nullability, identity, overload or escape equivalence |
| JO002 | String `+=` under a loop ancestor | Recommendation | Does not prove intermediate strings unobservable or conversion order equivalent |
| JO003 | Math sqrt/abs/sin/cos with literal arguments under a loop | Recommendation | Initialization/exception timing and HotSpot benefits unverified |
| JO004 | No-argument construction of ArrayList, HashMap, HashSet, LinkedHashMap, LinkedHashSet or StringBuilder | Recommendation | Does not infer a size; inspect a bounded capacity manually |
| JO005 | String.matches / Pattern.compile with literal regex under a loop | Recommendation | Null receiver checks, invalid regex timing, empty inputs and cache lifetimes |
| JO006 | java.lang.StringBuffer construction | Recommendation | Thread confinement, escape and monitor behavior unverified |
| JO007 | `new` object expression under a loop | Recommendation | Constructors, initialization, identity, escaping references and exceptions |
| JO010 | Known JDK map containsKey call under a loop | Recommendation | Not proof of redundant get or repeated key; concrete map, key effects and concurrent mutation require inspection |
| JO101 | Adjacent int/long right-identity bytecode pairs | SAFE, applied in bytecode stage | Only top-level, non-synthetic methods with no applicable opt-out |
| JO008 / JO009 | Loop fusion / unverified aliasing diagnostics | Reserved, not emitted | Dependency and alias proofs not implemented |

Ancestor-loop detection is intentionally broad: code in a lambda/local class lexically
inside a loop can be reported even if its execution is deferred. JO004 can be useful
outside loops, but may also flag deliberately empty collections. These are clearly
marked opportunities and never applied automatically.

## Applied example

```java
static long calculate(long value) {
    return (value + 0L) * 1L;
}
```

The optimizer removes `LCONST_0; LADD` and `LCONST_1; LMUL`, leaving the equivalent of
`return value;`. Source text is not rewritten. [Recorded bytecode before](validation/before-bytecode.txt)
and [after](validation/after-bytecode.txt) show a benchmark loop transformation.

JO101 accepts these right identities:

| Type | Constant and operation |
|---|---|
| int | add/subtract/or/xor 0; multiply/divide 1; and -1; shift left/right/unsigned right by 0 |
| long | add/subtract/or/xor 0L; multiply/divide 1L; shift left/right/unsigned right by int 0 |

It never rewrites floating-point arithmetic, multiplication by zero, division by an
unknown value, arbitrary constant expressions, method calls or control flow.
HotSpot commonly removes the same work; bytecode reduction is not evidence of a
steady-state performance gain.

## Recommendations that must not become automatic rewrites yet

```java
Integer n = null;
return n + 0; // Unboxing must still throw; no primitive-local rewrite.
```

```java
for (String value : emptyList) {
    value.matches("["); // Must not start throwing before an empty loop.
}
```

```java
String text = "";
for (Object value : values) text += value;
// toString calls, null conversions, exceptions and intermediate uses need proofs.
```

Similarly, moving `Math.sqrt(144)` out of a zero-trip loop can alter class
initialization timing. Reserving a huge collection capacity can change allocation
failure timing. Fusion can reorder array exceptions and writes through aliases.
Unused constructors can still validate, initialize classes, acquire resources or
throw. Public records and object models are not automatically converted to SoA.

Unreachable code, unused assignments, common subexpression elimination, general
constant propagation, redundant bounds checks, loop unrolling and dead allocation
elimination remain unsupported. Many are already javac/HotSpot responsibilities.
