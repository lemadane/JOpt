"""Javac service discovery, every diagnostic rule, controls and reporting."""
import json
from .support import E2ECase, snapshot


class CompilerE2E(E2ECase):
    def analyze(self, source, label="analysis", options="mode=SAFE"):
        reports = self.work / label
        reports.mkdir()
        output, result = self.compile(source, output=label + "-classes", plugin=options +
            f" json={reports}/findings.json sarif={reports}/findings.sarif summary={reports}/summary.txt")
        return output, reports, result

    def test_service_discovery_is_opt_in_and_all_modes_preserve_bytecode(self):
        source = self.fixture("Diagnostics.java")
        raw, result = self.compile(source, "baseline")
        self.assertNotIn("JOpt Compilation Report", result.stderr)
        expected = self.execute(raw, "Diagnostics").stdout
        for mode in ("SAFE", "ANALYZE", "DISABLED"):
            output, reports, result = self.analyze(source, mode, "mode=" + mode)
            self.assertEqual(snapshot(raw), snapshot(output), mode)
            self.assertEqual(expected, self.execute(output, "Diagnostics").stdout)
            self.assertEqual(mode != "DISABLED", (reports / "findings.json").exists())
            self.assertEqual(mode != "DISABLED", "JOpt Compilation Report" in result.stderr)
        _, _, result = self.analyze(source, "default", "")
        self.assertIn("Optimization mode: SAFE", result.stderr)

    def test_every_rule_reports_locations_statuses_and_actual_counts(self):
        source = self.fixture("Diagnostics.java")
        _, reports, _ = self.analyze(source)
        findings = json.loads((reports / "findings.json").read_text())
        catalog_source = self.source("Catalog.java", """
public class Catalog {
    public static void main(String[] args) {
        io.github.lemadane.jopt.compiler.PerformanceRule.catalog().forEach(rule -> System.out.println(rule.id()));
    }
}
""")
        catalog_classes, _ = self.compile(catalog_source, "catalog")
        registered = set(self.execute(catalog_classes, "Catalog", cp=(self.ctx.compiler_cp,)).stdout.splitlines())
        self.assertEqual(registered, {f["ruleId"] for f in findings}, "Every registered detector needs an E2E fixture")
        self.assertEqual(8, sum(f["ruleId"] == "JO001" for f in findings))
        source_lines = source.read_text().splitlines()
        expected_tokens = {
            "JO001": ("Integer", "Long", "Double", "Float", "Short", "Byte", "Boolean", "Character"),
            "JO002": ("result +=",), "JO003": ("Math.sqrt",),
            "JO004": ("new ArrayList", "new HashMap"),
            "JO005": (".matches(", "Pattern.compile"), "JO006": ("new StringBuffer",),
            "JO007": ("new String(value)",), "JO010": (".containsKey(",),
        }
        for finding in findings:
            self.assertEqual("OPPORTUNITY", finding["status"])
            self.assertEqual(source.as_uri(), finding["source"])
            self.assertGreater(finding["line"], 0)
            self.assertLessEqual(finding["line"], len(source_lines))
            self.assertTrue(any(token in source_lines[finding["line"] - 1] for token in expected_tokens[finding["ruleId"]]), finding)
            self.assertEqual("BALANCED", finding["strategy"])
            self.assertTrue(finding["correction"])
        sarif = json.loads((reports / "findings.sarif").read_text())
        self.assertEqual("2.1.0", sarif["version"])
        self.assertEqual(len(findings), len(sarif["runs"][0]["results"]))
        for finding, entry in zip(findings, sarif["runs"][0]["results"]):
            location = entry["locations"][0]["physicalLocation"]
            self.assertEqual(finding["line"], location["region"]["startLine"])
            self.assertEqual(finding["source"], location["artifactLocation"]["uri"])
            self.assertEqual(finding["ruleId"], entry["ruleId"])
        summary = (reports / "summary.txt").read_text()
        self.assertIn(f"Opportunities found: {len(findings)}", summary)
        self.assertIn("Transformations: 0", summary)
        self.assertIn("Classes analyzed: 1", summary)
        self.assertIn("Methods analyzed: 2", summary)
        self.assertEqual(findings, sorted(findings, key=lambda f: (f["source"], f["line"], f["ruleId"])))

    def test_reports_are_deterministic_and_handle_unicode_source_paths(self):
        source = self.source('unicode-π"/Sample.java', 'class Sample { void f() { Integer x=1; } }')
        _, first, _ = self.analyze(source, "first")
        _, second, _ = self.analyze(source, "second")
        for filename in ("findings.json", "findings.sarif"):
            self.assertEqual((first / filename).read_bytes(), (second / filename).read_bytes())
            json.loads((first / filename).read_text())

    def test_all_strategies_and_global_rule_controls(self):
        source = self.fixture("Diagnostics.java")
        for strategy in ("AUTO", "CPU", "MEMORY", "BALANCED", "IO"):
            _, reports, _ = self.analyze(source, strategy, "strategy=" + strategy + " disable=JO004,JO005")
            findings = json.loads((reports / "findings.json").read_text())
            if strategy == "IO":
                self.assertEqual([], findings)
            else:
                self.assertTrue(findings)
                self.assertTrue(all(f["strategy"] == strategy for f in findings))
                self.assertFalse(any(f["ruleId"] in ("JO004", "JO005") for f in findings))

    def test_annotation_scope_and_symbol_resolution(self):
        source = self.source("Scopes.java", '''
import io.github.lemadane.jopt.*;
class Scopes {
    static class StringBuffer {}
    @NoOptimize void a() { Integer n=0; }
    @Optimize(disabledRules={"JO001"}) void b() { Integer n=0; }
    @Optimize(Strategy.IO) void c() { Integer n=0; }
    @NoOptimize static class Nested { @Optimize void d() { Integer n=0; } }
    void e() { var b=new StringBuffer(); }
    @Optimize(Strategy.CPU) void active() { Integer n=0; }
}
@Optimize(disabledRules={"JO001"}) class ClassExcluded { @Optimize void f() { Integer n=0; } }
''')
        _, reports, _ = self.analyze(source)
        findings = json.loads((reports / "findings.json").read_text())
        self.assertEqual(1, len(findings))
        self.assertEqual("JO001", findings[0]["ruleId"])
        self.assertEqual("CPU", findings[0]["strategy"])

    def test_invalid_configuration_fails_compilation(self):
        source = self.source("BadConfig.java", "class BadConfig {}")
        for index, option in enumerate(("bad=1", "mode=SAFE mode=ANALYZE", "mode=EXPERIMENTAL", "mode=typo", "strategy=typo", "disable=JO999")):
            _, result = self.compile(source, "bad-" + str(index), plugin=option, failure=True)
            self.assertIn("Exception", result.stderr, option)

    def test_syntax_errors_and_report_write_errors_fail_visibly(self):
        source = self.source("Broken.java", "class Broken { MissingType value; }")
        _, result = self.compile(source, plugin="mode=SAFE", failure=True)
        self.assertIn("cannot find symbol", result.stderr)
        source = self.source("Valid.java", "class Valid { void f() { Integer x=0; } }")
        bad_report = self.work / "existing-directory"
        bad_report.mkdir()
        (bad_report / "keep").write_text("do not overwrite")
        _, result = self.compile(source, "write-error", plugin=f"json={bad_report}", failure=True)
        self.assertIn("Cannot write JOpt report", result.stderr)
        self.assertEqual("do not overwrite", (bad_report / "keep").read_text())
