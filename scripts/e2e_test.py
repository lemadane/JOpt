#!/usr/bin/env python3
"""Run JOpt's black-box E2E suite sequentially and write CI-readable evidence."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import unittest
import xml.etree.ElementTree as ET

from e2e import support
from e2e.compiler import CompilerE2E
from e2e.optimizer import OptimizerE2E
from e2e.runtime import RuntimeE2E
from e2e.build_tools import BuildToolsE2E
from e2e.ai import AIE2E


def major_version(home):
    result = subprocess.run([str(home / "bin/java"), "-version"], capture_output=True, text=True, timeout=30)
    match = re.search(r'version "(\d+)', result.stdout + result.stderr)
    if result.returncode or not match:
        raise ValueError(f"Cannot determine Java version for {home}")
    return int(match[1])


def java_home(value=None):
    if value:
        home = Path(value).resolve()
    elif os.environ.get("JAVA_HOME"):
        home = Path(os.environ["JAVA_HOME"]).resolve()
    else:
        executable = shutil.which("java")
        if not executable:
            raise ValueError("A JDK 21+ is required; supply --java-home")
        home = Path(executable).resolve().parent.parent
    if major_version(home) < 21:
        raise ValueError("JOpt E2E tests require JDK 21 or newer")
    return home


def vector_home(value, selected):
    candidates = [Path(value)] if value else [selected]
    if not value:
        candidates += [Path(os.environ[key]) for key in ("JAVA21_HOME", "JAVA_HOME_21_X64", "JAVA_HOME_21_ARM64") if key in os.environ]
        candidates += sorted((Path.home() / ".sdkman/candidates/java").glob("21*"))
        candidates += sorted(Path("/usr/lib/jvm").glob("*21*"))
    for candidate in candidates:
        try:
            if major_version(candidate) == 21:
                return candidate.resolve()
        except (OSError, ValueError):
            continue
    raise ValueError("SIMD E2E tests require JDK 21; supply --vector-java-home or JAVA21_HOME")


class RecordedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []
        self.started = {}

    def startTest(self, test):
        self.started[test.id()] = time.monotonic()
        super().startTest(test)

    def record(self, test, status, detail=""):
        self.records.append({"name": test.id(), "status": status,
                             "seconds": time.monotonic() - self.started[test.id()], "detail": detail})

    def addSuccess(self, test):
        self.record(test, "passed"); super().addSuccess(test)

    def addFailure(self, test, error):
        self.record(test, "failure", self._exc_info_to_string(error, test)); super().addFailure(test, error)

    def addError(self, test, error):
        self.record(test, "error", self._exc_info_to_string(error, test)); super().addError(test, error)

    def addSkip(self, test, reason):
        self.record(test, "skipped", reason); super().addSkip(test, reason)


def write_reports(context, records, scope):
    summary = {"javaHome": str(context.java_home), "javaVersion": context.major,
               "vectorJavaHome": str(context.vector_home), "scope": scope,
               "filter": context.filter, "buildSkipped": context.build_skipped,
               "commands": context.commands, "cases": records,
               "passed": sum(r["status"] == "passed" for r in records),
               "failed": sum(r["status"] in ("failure", "error") for r in records),
               "skipped": sum(r["status"] == "skipped" for r in records)}
    (context.reports / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    suite = ET.Element("testsuite", name="JOpt E2E", tests=str(len(records)),
                       failures=str(sum(r["status"] == "failure" for r in records)),
                       errors=str(sum(r["status"] == "error" for r in records)),
                       skipped=str(summary["skipped"]), time=str(sum(r["seconds"] for r in records)))
    for record in records:
        classname, name = record["name"].rsplit(".", 1)
        case = ET.SubElement(suite, "testcase", classname=classname, name=name, time=f'{record["seconds"]:.3f}')
        if record["status"] != "passed":
            ET.SubElement(case, record["status"]).text = record["detail"]
    ET.indent(suite)
    ET.ElementTree(suite).write(context.reports / "results.xml", encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java-home", help="JDK used by public CLI, consumer and Maven tests; defaults to JAVA_HOME")
    parser.add_argument("--vector-java-home", help="JDK 21 for the isolated incubator API")
    parser.add_argument("--suite", action="append", choices=("compiler", "optimizer", "runtime", "build-tools", "ai"), help="Select a subset; default is all suites")
    parser.add_argument("--filter", default="", help="Run only test IDs containing this text")
    parser.add_argument("--skip-build", action="store_true", help="Use existing artifacts; only for focused reruns after a successful preparation")
    options = parser.parse_args()
    selected = java_home(options.java_home)
    vector = vector_home(options.vector_java_home, selected)
    major = major_version(selected)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    name = f"java-{major}-{stamp}"
    context = support.Context(selected, vector, major, support.ROOT / "build/reports/e2e" / name,
                              support.ROOT / "build/e2e-work" / name)
    context.env["JOPT_JAVA_INSTALLATIONS"] = f"{selected},{vector}"
    context.filter = options.filter
    context.build_skipped = options.skip_build
    support.CONTEXT = context
    scope = options.suite or ["compiler", "optimizer", "runtime", "build-tools", "ai"]
    print(f"JOpt E2E: Java {major}; reports: {context.reports}", flush=True)
    if not options.skip_build:
        print("Building artifacts, running unit tests and installing test tooling to Maven Local...", flush=True)
        started = time.monotonic()
        try:
            context.prepare()
        except Exception as error:
            write_reports(context, [{"name": "preparation.build", "status": "error",
                                     "seconds": time.monotonic() - started, "detail": str(error)}], scope)
            print(str(error), file=sys.stderr)
            return 1
    classes = {"compiler": CompilerE2E, "optimizer": OptimizerE2E, "runtime": RuntimeE2E, "build-tools": BuildToolsE2E, "ai": AIE2E}
    suite = unittest.TestSuite()
    for group in scope:
        for test in unittest.defaultTestLoader.loadTestsFromTestCase(classes[group]):
            if options.filter in test.id():
                suite.addTest(test)
    if not suite.countTestCases():
        parser.error("No tests match the selected suites/filter")
    runner = unittest.TextTestRunner(verbosity=2, resultclass=RecordedResult)
    result = runner.run(suite)
    write_reports(context, result.records, scope)
    print(f"E2E evidence: {context.reports}\nCommand logs: {context.logs}", flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
