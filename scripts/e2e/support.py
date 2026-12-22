"""Shared process and artifact helpers; no third-party Python dependencies."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "integration-tests/e2e/fixtures"
CONTEXT = None


def artifact(module):
    jars = [p for p in (ROOT / module / "build/libs").glob("*.jar")
            if not p.name.endswith(("-sources.jar", "-javadoc.jar"))]
    if len(jars) != 1:
        raise AssertionError(f"Expected one artifact for {module}, found {jars}; run a clean build")
    return jars[0]


def classpath(*paths):
    return os.pathsep.join(str(p) for p in paths)


def snapshot(directory):
    return {str(p.relative_to(directory)): p.read_bytes()
            for p in directory.rglob("*") if p.is_file() and not p.is_symlink()}


class Context:
    def __init__(self, java_home, vector_home, major, reports, work):
        self.java_home, self.vector_home, self.major = java_home, vector_home, major
        self.reports, self.work = reports, work
        self.logs = reports / "commands"
        self.logs.mkdir(parents=True)
        self.work.mkdir(parents=True)
        self.commands = 0
        self.env = dict(os.environ, JAVA_HOME=str(java_home))
        self.env["PATH"] = str(java_home / "bin") + os.pathsep + self.env.get("PATH", "")
        self.wrapper = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")

    def run(self, *args, cwd=ROOT, failure=False, timeout=300):
        self.commands += 1
        log = self.logs / f"{self.commands:04d}-{Path(str(args[0])).stem}.log"
        try:
            result = subprocess.run([str(a) for a in args], cwd=cwd, env=self.env,
                                    text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    timeout=timeout)
        except subprocess.TimeoutExpired as error:
            log.write_text(f"Command: {args!r}\nTIMEOUT after {timeout}s\n{error.stdout!r}\n{error.stderr!r}\n")
            raise AssertionError(f"Command timed out; see {log}") from error
        log.write_text(f"Command: {args!r}\nDirectory: {cwd}\nExit: {result.returncode}\n"
                       f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}", encoding="utf-8")
        if (result.returncode != 0) != failure:
            raise AssertionError(f"Unexpected exit {result.returncode}; expected {'failure' if failure else 'success'}. "
                                 f"See {log}\n{(result.stdout + result.stderr)[-6000:]}")
        return result

    def prepare(self):
        self.run(self.wrapper, "-PexperimentalVector", f"-PjavaVersion={self.major}",
                 f"-Porg.gradle.java.installations.paths={self.java_home},{self.vector_home}",
                 "build", ":jopt-optimizer:installDist", "joptAnalyze", "joptReport",
                 *[f":{m}:publishToMavenLocal" for m in
                   ("jopt-annotations", "jopt-core", "jopt-compiler", "jopt-optimizer")],
                 "--console=plain", timeout=600)

    @property
    def compiler_cp(self):
        return classpath(*(artifact(m) for m in ("jopt-compiler", "jopt-core", "jopt-annotations")))

    @property
    def optimizer(self):
        return ROOT / "jopt-optimizer/build/install/jopt-optimizer/bin" / (
            "jopt-optimizer.bat" if os.name == "nt" else "jopt-optimizer")


class E2ECase(unittest.TestCase):
    def setUp(self):
        self.ctx = CONTEXT
        self.work = self.ctx.work / type(self).__name__ / self._testMethodName
        self.work.mkdir(parents=True)

    def fixture(self, name):
        source = self.work / name
        shutil.copyfile(FIXTURES / name, source)
        return source

    def source(self, name, contents):
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def compile(self, source, output="classes", plugin=None, cp=(), extra=(), home=None, failure=False):
        target = self.work / output
        target.mkdir(parents=True, exist_ok=True)
        tool = (home or self.ctx.java_home) / "bin/javac"
        args = [tool, "-J-Duser.language=en", "-J-Duser.country=US", "--release", "21", "-encoding", "UTF-8", "-g", "-cp", classpath(self.ctx.compiler_cp, *cp), "-d", target]
        if plugin is not None:
            args.append("-Xplugin:JOpt" + (" " + plugin if plugin else ""))
        result = self.ctx.run(*args, *extra, source, cwd=self.work, failure=failure)
        return target, result

    def execute(self, classes, main, *args, cp=(), extra=(), home=None, failure=False):
        return self.ctx.run((home or self.ctx.java_home) / "bin/java", "-Xverify:all", *extra,
                            "-cp", classpath(classes, *cp), main, *args, failure=failure)

    def optimize(self, raw, name="optimized", mode="SAFE", disabled="", report=True, failure=False):
        output = self.work / name
        report_file = self.work / (name + ".json")
        result = self.ctx.run(self.ctx.optimizer, raw, output, mode,
                              report_file if report else "-", disabled, failure=failure)
        findings = json.loads(report_file.read_text()) if report_file.exists() else None
        return output, findings, result

    def javap(self, classes, name):
        return self.ctx.run(self.ctx.java_home / "bin/javap", "-c", "-p", "-l", "-classpath", classes, name).stdout
