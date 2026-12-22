# Optional AI-assisted review

For project context and guidance to give an AI assistant, start with [AI.md](../AI.md).

JOpt's Python developer CLI turns compiler findings into explanations and proposed
source edits. The javac plugin and bytecode optimizer remain deterministic and have
no AI dependency. No API key is needed for ordinary builds, runtime use, or CI tests.
This is an initial review assistant, not an autonomous optimizer or a semantic verifier.

## Prepare and inspect a local bundle

Requirements: Python 3.10+ and this checkout. There are no additional Python packages.
Source files and JSON inputs must be UTF-8.
Generate a fresh compiler JSON report against the source you intend to review:

```sh
./gradlew joptReport
python3 scripts/jopt_ai.py prepare --project . \
  --report jopt-examples/build/reports/jopt/analysis.json \
  --output build/ai-bundle.json
```

For a consuming Gradle project, normal analysis reports are under
`build/reports/jopt/main/analysis/analysis.json`; explicit `joptReport` uses
`build/reports/jopt/analyze-main/analysis.json`. Point `--project` at the consuming
project root and invoke the CLI from your JOpt checkout. Repeat `--report` for other
source sets. Use compiler JSON, not SARIF or bytecode transformation reports.

Preparation performs no network calls. The bundle includes only reported Java files,
but includes their **complete contents**, not just relevant lines. Review it before
sending; it may contain proprietary code or credentials embedded in Java source.
Unreferenced files are excluded. Source paths must be inside the selected project;
symlinked sources and traversal paths are rejected. Output paths must be new.

Bundles contain stable finding IDs, relative paths, source snapshots and SHA-256
integrity hashes. Limits are 100 findings, 20 files, 64 KiB per file and 512 KiB of
total source. JSON inputs and provider responses are capped at 2 MiB. Split analysis
into smaller source sets when these limits are exceeded. Duplicated findings across
reports are deduplicated. Empty reports produce an empty bundle.

## Request suggestions explicitly

Set `OPENAI_API_KEY` and `JOPT_AI_MODEL` through your environment or secret manager.
Choose a model available to your account that supports Responses and Structured
Outputs; JOpt deliberately does not pin a model or silently substitute one.

```sh
python3 scripts/jopt_ai.py suggest \
  --bundle build/ai-bundle.json --output build/ai-review
```

This command sends the bundle to `https://api.openai.com/v1/responses`. It uses the
documented [Responses API](https://developers.openai.com/api/docs/guides/migrate-to-responses)
and [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
Requests set `store: false`, include no tools and use a strict JSON schema. This is
not a claim of zero provider retention; your provider/account's data policies apply.
API usage may incur charges. The key is read from the environment, never written to
the review artifacts. There are no automatic retries. Requests time out after 120
seconds; refusals, incomplete results and invalid proposals fail without saving a patch.

Options:

| Option | Purpose |
|---|---|
| `--model NAME` | Override `JOPT_AI_MODEL` |
| `--api-key-env NAME` | Read the key from a different environment variable |
| `--endpoint URL` | Explicit Responses-compatible endpoint; HTTPS required except loopback HTTP for local development |
| `--max-output-tokens N` | Response budget, 256–32768; default 8192 |
| `--response FILE` | Validate a saved proposal offline; no API request or credentials required |

Custom providers must implement the same Responses and Structured Outputs contract;
Chat Completions-only endpoints are not supported. Redirects are refused. An empty
bundle produces an explanatory review without contacting a provider.

## Review and validate

The output directory contains:

* `review.md`: finding locations, explanations, risks and recommended validation.
* `suggestions.json`: the validated structured proposal.
* `changes.patch`: a deterministic unified diff against the bundled snapshots.
* `metadata.json`: execution mode, requested model and a bundle integrity identifier.

Each finding must be explained exactly once, individually or in a group. Suggestions
can contain no edits when evidence is insufficient. Edits can only affect Java files
referenced by the associated findings. Original text must match exactly once, and
edits cannot overlap. Unknown files, missing finding coverage, invalid responses and
ambiguous replacements are rejected. These are structural checks, not proof of Java
correctness or performance. Model explanations and validation commands remain untrusted
suggestions; the CLI never executes them.

Before manually applying a nonempty patch, inspect `review.md` and `changes.patch`:

```sh
python3 scripts/jopt_ai.py check --bundle build/ai-bundle.json --project .
git apply --check build/ai-review/changes.patch
# After reviewing the proposed edits:
git apply build/ai-review/changes.patch
./gradlew build
```

Run application-specific tests and representative benchmarks too. The CLI does not
apply changes, run tests, run benchmarks, or claim results. `check` verifies that
current source bytes match the prepared snapshots. It cannot establish that the
original compiler report was fresh; regenerate reports before preparing a bundle.
Re-prepare after source changes. A clean test run or successful patch application
alone does not prove equivalence or a speedup. Normal review must also check annotation
opt-outs, application contracts and behavior outside the bundled files.

## Offline proposals and tests

A saved response must be a proposal object, not the outer Responses API envelope:

```json
{
  "summary": "Review this allocation opportunity after profiling.",
  "suggestions": [{
    "findingIds": ["F0001"],
    "explanation": "More caller context is needed before changing this code.",
    "risks": ["Changing null handling could alter behavior."],
    "validation": ["Add null-input tests and measure a representative workload."],
    "edits": []
  }]
}
```

Each edit uses `{"path":"src/Example.java","original":"exact old text","replacement":"new text"}`.
Use IDs and paths from the actual bundle, covering all findings. Then run:

```sh
python3 scripts/jopt_ai.py suggest --bundle build/ai-bundle.json \
  --response proposal.json --output build/offline-review
python3 -m unittest discover -s scripts/tests -v
python3 scripts/e2e_test.py --suite ai
```

The contract tests use a local HTTP server, test refusal/error/redirect paths, validate
source boundaries and stale snapshots, and apply generated patches only in disposable
fixtures. E2E cases consume real javac reports, manually apply a fixture proposal,
recompile and run the resulting application, and cover explanations for every current
rule. CI requires no API secret and makes no remote model requests. These tests verify
the workflow and API contract; they do not evaluate live model suggestion quality.

Validated locally on 2026-12-22: all 17 offline contract tests passed, and both AI
E2E cases passed on Java 21.0.9 and Java 25.0.2, with build preparation enabled.
No live paid model request was made. The earlier 30-case E2E results and these two
additional cases are recorded separately in [E2E testing](e2e-testing.md).
