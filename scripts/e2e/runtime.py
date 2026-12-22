"""External consumers link only runtime/profiler/vector artifacts, never compiler tooling."""
from .support import E2ECase, artifact


class RuntimeE2E(E2ECase):
    def test_runtime_library_in_a_standalone_consumer(self):
        jar = artifact("jopt-runtime")
        output, _ = self.compile(self.fixture("RuntimeConsumer.java"), cp=(jar,))
        self.assertEqual("RUNTIME_OK\n", self.execute(output, "RuntimeConsumer", cp=(jar,)).stdout)

    def test_optional_simd_matches_scalar_and_requires_explicit_module(self):
        jars = (artifact("jopt-runtime"), artifact("jopt-vector"))
        flags = ("--add-modules", "jdk.incubator.vector")
        output, _ = self.compile(self.fixture("VectorConsumer.java"), cp=jars, extra=flags, home=self.ctx.vector_home)
        self.assertEqual("VECTOR_OK\n", self.execute(output, "VectorConsumer", cp=jars,
                         extra=flags, home=self.ctx.vector_home).stdout)
        failed = self.execute(output, "VectorConsumer", cp=jars, home=self.ctx.vector_home, failure=True)
        self.assertIn("NoClassDefFoundError", failed.stderr)

    def test_jfr_recording_consumer_and_offline_cli(self):
        jar = artifact("jopt-profiler")
        output, _ = self.compile(self.fixture("RecordingConsumer.java"), cp=(jar,))
        recording = self.work / "sample.jfr"
        self.assertEqual("JFR_OK\n", self.execute(output, "RecordingConsumer", recording, cp=(jar,)).stdout)
        result = self.ctx.run(self.ctx.java_home / "bin/java", "-cp", jar,
                              "io.github.lemadane.jopt.profiler.JfrSummary", recording)
        self.assertIn("jopt.E2E=2", result.stdout)
        self.assertEqual(sorted(result.stdout.splitlines()), result.stdout.splitlines())

    def test_jfr_cli_rejects_missing_corrupt_recordings_and_bad_usage(self):
        command = (self.ctx.java_home / "bin/java", "-cp", artifact("jopt-profiler"),
                   "io.github.lemadane.jopt.profiler.JfrSummary")
        result = self.ctx.run(*command, failure=True)
        self.assertIn("Usage:", result.stderr)
        self.ctx.run(*command, self.work / "missing.jfr", failure=True)
        broken = self.work / "bad.jfr"; broken.write_text("not a recording")
        self.ctx.run(*command, broken, failure=True)
