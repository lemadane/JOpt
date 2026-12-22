#!/usr/bin/env python3
"""Optional AI review of JOpt findings; never applies changes or runs model commands."""
import argparse
import os
from pathlib import Path
import sys

from jopt_ai.provider import DEFAULT_ENDPOINT, request_proposal
from jopt_ai.workflow import (WorkflowError, check_sources, load_bundle, new_output,
                              parse_json, prepare, read_text, save_bundle, save_review)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("prepare", help="Create a local bundle; does not contact any provider")
    export.add_argument("--project", required=True, type=Path)
    export.add_argument("--report", required=True, type=Path, action="append", help="Compiler JSON report; repeat for multiple source sets")
    export.add_argument("--output", required=True, type=Path, help="New bundle JSON path")
    suggest = commands.add_parser("suggest", help="Request AI review, or validate a saved response offline")
    suggest.add_argument("--bundle", required=True, type=Path)
    suggest.add_argument("--output", required=True, type=Path, help="New directory for review.md, suggestions.json and changes.patch")
    suggest.add_argument("--model", default=os.environ.get("JOPT_AI_MODEL"), help="Responses/Structured Outputs model; or set JOPT_AI_MODEL")
    suggest.add_argument("--endpoint", default=DEFAULT_ENDPOINT, help="Responses API endpoint; default: OpenAI")
    suggest.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Name of the environment variable containing the key")
    suggest.add_argument("--max-output-tokens", type=int, default=8192)
    suggest.add_argument("--response", type=Path, help="Offline proposal JSON matching the documented schema; makes no network request")
    check = commands.add_parser("check", help="Verify that bundled source snapshots still match the project")
    check.add_argument("--bundle", required=True, type=Path)
    check.add_argument("--project", required=True, type=Path)
    options = parser.parse_args(argv)
    try:
        if options.command == "prepare":
            bundle = prepare(options.project, options.report)
            save_bundle(bundle, options.output)
            print(f"Prepared {len(bundle['findings'])} findings and {len(bundle['files'])} complete Java source files in {options.output}")
            print("Nothing was sent. Inspect this bundle before invoking suggest with a provider.")
        elif options.command == "check":
            bundle = load_bundle(options.bundle)
            check_sources(bundle, options.project)
            print("Source snapshots match. This does not validate the report's age or the proposed changes' semantics.")
        else:
            bundle = load_bundle(options.bundle)
            new_output(options.output)  # Refuse overwrites before making a paid request.
            if options.response:
                proposal = parse_json(read_text(options.response))
                metadata = {"mode": "offline", "model": None}
            elif not bundle["findings"]:
                proposal = {"summary": "No compiler opportunities to review.", "suggestions": []}
                metadata = {"mode": "no-findings", "model": None}
            else:
                if not options.model:
                    raise WorkflowError("Specify --model or JOPT_AI_MODEL")
                print(f"Sending the selected bundle ({len(bundle['files'])} Java files) to the configured provider.", flush=True)
                proposal = request_proposal(bundle, options.model, options.endpoint, options.api_key_env, options.max_output_tokens)
                metadata = {"mode": "api", "model": options.model}
            count = save_review(bundle, proposal, options.output, metadata)
            print(f"Saved review and proposed patch for {count} files to {options.output}")
            print("No application files changed. Review the patch, check source freshness, and run your tests and benchmarks.")
        return 0
    except (WorkflowError, OSError, UnicodeError) as error:
        print(f"JOpt AI: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
