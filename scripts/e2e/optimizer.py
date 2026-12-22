"""Public optimizer launcher, JVM verifier, packaged programs and filesystem boundaries."""
import zipfile
from .support import E2ECase, snapshot


class OptimizerE2E(E2ECase):
    def program(self):
        raw, _ = self.compile(self.fixture("Semantics.java"))
        (raw / "payload.txt").write_text("resource preserved\n")
        return raw

    def test_differential_program_all_identity_operations_and_side_effects(self):
        raw = self.program()
        before = snapshot(raw)
        expected = self.execute(raw, "Semantics").stdout
        optimized, findings, _ = self.optimize(raw)
        self.assertTrue(expected.startswith("SEMANTICS_OK:"))
        self.assertEqual(expected, self.execute(optimized, "Semantics").stdout)
        self.assertEqual(before, snapshot(raw), "Input classes/resources must not be rewritten")
        self.assertEqual((raw / "payload.txt").read_bytes(), (optimized / "payload.txt").read_bytes())
        self.assertTrue(findings)
        self.assertTrue(all(f["status"] == "APPLIED" and f["ruleId"] == "JO101" for f in findings))
        # All 19 supported int/long identity opcodes occur in the fixture.
        opcodes = {int(f["message"].rsplit(" ", 1)[1]) for f in findings}
        self.assertEqual({96, 100, 128, 130, 120, 122, 124, 104, 108, 126,
                          97, 101, 129, 131, 105, 109, 121, 123, 125}, opcodes)
        self.assertTrue(all(f["line"] > 0 for f in findings))
        self.assertFalse(any("floating(" in f["message"] or "single(" in f["message"] for f in findings))
        self.assertIn("LineNumberTable", self.javap(optimized, "Semantics"))

    def test_packaged_jar_runs_without_optimizer_dependencies(self):
        raw = self.program()
        optimized, _, _ = self.optimize(raw)
        jar = self.work / "application.jar"
        self.ctx.run(self.ctx.java_home / "bin/jar", "--create", "--file", jar,
                     "--main-class", "Semantics", "-C", optimized, ".")
        result = self.ctx.run(self.ctx.java_home / "bin/java", "-Xverify:all", "-jar", jar)
        self.assertEqual(self.execute(raw, "Semantics").stdout, result.stdout)
        with zipfile.ZipFile(jar) as archive:
            self.assertEqual(b"resource preserved\n", archive.read("payload.txt"))
            self.assertFalse(any("org/objectweb/asm" in n or "io/github/lemadane/jopt" in n for n in archive.namelist()))

    def test_analyze_disabled_rule_opt_out_and_idempotence(self):
        raw = self.program()
        for mode in ("ANALYZE", "DISABLED"):
            output, findings, _ = self.optimize(raw, mode, mode=mode)
            self.assertEqual([], findings)
            self.assertEqual(snapshot(raw), snapshot(output))
        output, findings, _ = self.optimize(raw, "rule-disabled", disabled="JO101")
        self.assertEqual([], findings)
        self.assertEqual(snapshot(raw), snapshot(output))
        first, _, _ = self.optimize(raw)
        second, findings, _ = self.optimize(first, "second-pass")
        self.assertEqual([], findings)
        self.assertEqual(snapshot(first), snapshot(second))
        output, findings, _ = self.optimize(raw, "no-report", report=False)
        self.assertIsNone(findings)
        self.assertEqual(self.execute(first, "Semantics").stdout, self.execute(output, "Semantics").stdout)

    def test_annotations_nested_classes_lambdas_and_class_policy(self):
        raw, _ = self.compile(self.fixture("Policies.java"))
        output, findings, _ = self.optimize(raw)
        self.assertEqual("POLICIES_OK\n", self.execute(output, "Policies").stdout)
        self.assertEqual(1, len(findings))
        self.assertIn("Policies.active(I)I", findings[0]["message"])
        for filename in snapshot(raw):
            if filename != "Policies.class":
                self.assertEqual((raw / filename).read_bytes(), (output / filename).read_bytes(), filename)
        self.assertIn("iadd", self.javap(output, "Policies"), "Excluded method instructions must remain")

    def test_cli_usage_unknown_modes_and_unknown_rules_fail(self):
        result = self.ctx.run(self.ctx.optimizer, failure=True)
        self.assertIn("Usage:", result.stderr)
        raw, _ = self.compile(self.source("Empty.java", "class Empty {}"))
        for mode in ("EXPERIMENTAL", "TYPO"):
            self.optimize(raw, "bad-" + mode, mode=mode, failure=True)
        _, _, result = self.optimize(raw, "bad-rule", disabled="JO999", failure=True)
        self.assertIn("Unknown JOpt rule", result.stderr)
        self.ctx.run(self.ctx.optimizer, self.work / "missing", self.work / "out", failure=True)

    def test_overlap_nonempty_outputs_and_report_overwrites_are_rejected(self):
        raw, _ = self.compile(self.source("Plain.java", "class Plain { int f(int x) { return x+0; } }"))
        before = snapshot(raw)
        for output in (raw, raw / "child", self.work):
            result = self.ctx.run(self.ctx.optimizer, raw, output, failure=True)
            self.assertIn("must not overlap", result.stderr)
        output = self.work / "occupied"
        output.mkdir(); (output / "keep").write_text("keep")
        result = self.ctx.run(self.ctx.optimizer, raw, output, failure=True)
        self.assertIn("must be empty", result.stderr)
        for report in (raw / "Plain.class", self.work / "destination/report.json"):
            result = self.ctx.run(self.ctx.optimizer, raw, self.work / "destination", "SAFE", report, failure=True)
            self.assertIn("Report must be outside", result.stderr)
        self.assertEqual(before, snapshot(raw))
        self.assertEqual("keep", (output / "keep").read_text())

    def test_symlink_parent_overlap_and_symlink_entries_are_rejected(self):
        raw, _ = self.compile(self.source("Plain.java", "class Plain {}"))
        alias = self.work / "alias"
        try:
            alias.symlink_to(raw, target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"Symlinks unavailable on this platform: {error}")
        result = self.ctx.run(self.ctx.optimizer, raw, alias / "out", failure=True)
        self.assertIn("must not overlap", result.stderr)
        target = self.work / "external.txt"; target.write_text("external")
        (raw / "external.txt").symlink_to(target)
        _, findings, result = self.optimize(raw, failure=True)
        self.assertIn("Symbolic links are not accepted", result.stderr)
        self.assertIsNone(findings, "A failed transformation must not write a success report")
        self.assertEqual("external", target.read_text())

    def test_empty_resource_only_malformed_and_whitespace_inputs(self):
        empty = self.work / "empty"; empty.mkdir()
        output, findings, result = self.optimize(empty, "empty-output")
        self.assertEqual([], findings); self.assertEqual({}, snapshot(output))
        self.assertIn("classes=0", result.stdout)
        resources = self.work / "resources with spaces"; resources.mkdir()
        (resources / "payload.txt").write_text("resource")
        output, findings, _ = self.optimize(resources, "output with spaces")
        self.assertEqual(snapshot(resources), snapshot(output)); self.assertEqual([], findings)
        broken = self.work / "broken"; broken.mkdir()
        (broken / "Broken.class").write_bytes(b"not a class")
        _, findings, _ = self.optimize(broken, "broken-output", failure=True)
        self.assertIsNone(findings)
        self.assertEqual(b"not a class", (broken / "Broken.class").read_bytes())
