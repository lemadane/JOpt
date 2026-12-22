# Roadmap and ecosystem boundaries

This release establishes a working safety-first foundation; the larger research
vision remains incremental work. Features are not represented by empty adapters.

1. Strengthen control/data-flow, effect and escape models. Today only attributed AST
   detectors and a local bytecode proof exist. Introduce explicit unknown/top lattice
   states before allowing facts to justify transformations.
2. Prove narrowly scoped primitive-local transformations with overload, nullability,
   boxing identity and external escape checks. Add source-map/debug behavior tests.
3. Investigate loop string accumulation while preserving intermediate observations,
   toString timing and string identity. Do not equate a StringBuilder recipe with a proof.
4. Implement bounded capacity inference and lazy regex reuse only with explicit
   resource/exception contracts. Until then retain recommendations.
5. Require proven dependencies, alias constraints and exception-order equivalence
   before loop fusion, allocation elimination or synchronization changes.
6. Broaden performance workloads, compilation overhead/startup experiments, JFR analysis,
   packaging matrices, generics/lambdas/annotation processors and mixed-language builds.
7. Validate publication coordinates, release signatures and hosting access with the
   maintainer before any remote publication.

## JBorrow interoperability design

No ownership annotations are trusted in this release. No JBorrow dependency or adapter
is shipped because no compatible verified-analysis artifact/protocol has been supplied.
An eventual adapter must validate producer identity/version, the exact source or class
artifact digest, analysis completion, scope and lifetimes, and revocation after code
changes. Only verified facts could strengthen alias/escape proofs. Annotation names or
reflection alone are never sufficient to remove copies or locks.

## Concur interoperability design

Concur remains responsible for asynchronous workflows, virtual threads, task execution
and lifecycle. JOpt remains responsible for local efficiency, diagnostics and explicit
numeric/primitive operations. No automatic application parallelization is implemented.
The optional `parallelSum` is a small explicitly invoked bounded numeric utility,
not a workflow engine or substitute for Concur.

## Research targets

The requested 20–30% allocation and 10–20% GC CPU improvements are research targets for
selected future allocation-heavy workloads. They have not been achieved or measured
by this release's identity-arithmetic benchmark. No Java-versus-Rust claim is made.
A result showing no benefit over HotSpot is useful evidence to avoid redundant work.
