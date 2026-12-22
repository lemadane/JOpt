"""Real javac findings -> optional AI review -> manually applied, verified Java."""
import json
import sys
from .support import E2ECase, ROOT


class AIE2E(E2ECase):
    def cli(self, *args, failure=False):
        return self.ctx.run(sys.executable, ROOT / "scripts/jopt_ai.py", *args, failure=failure)

    def test_compiler_report_to_reviewed_patch_and_recompiled_application(self):
        source = self.source("Consumer.java", '''public class Consumer {
    public static void main(String[] args) {
        Integer value = 7;
        if (value + 1 != 8) throw new AssertionError();
        System.out.println("AI_CONSUMER_OK");
    }
}
''')
        report = self.work / "analysis.json"
        classes, _ = self.compile(source, plugin=f"mode=ANALYZE json={report}")
        original_output = self.execute(classes, "Consumer").stdout
        bundle = self.work / "bundle.json"
        self.cli("prepare", "--project", self.work, "--report", report, "--output", bundle)
        data = json.loads(bundle.read_text())
        self.assertEqual(["JO001"], [f["ruleId"] for f in data["findings"]])
        response = self.source("response.json", json.dumps({
            "summary": "Consider a primitive for this initialized local.",
            "suggestions": [{"findingIds": [data["findings"][0]["id"]],
                             "explanation": "The local is assigned 7 and only used in arithmetic.",
                             "risks": ["This does not establish an allocation or throughput improvement."],
                             "validation": ["Compile and execute the consumer; benchmark before claiming a gain."],
                             "edits": [{"path": "Consumer.java", "original": "Integer value = 7;",
                                        "replacement": "int value = 7;"}]}]}))
        review = self.work / "review"
        before = source.read_bytes()
        self.cli("suggest", "--bundle", bundle, "--response", response, "--output", review)
        self.assertEqual(before, source.read_bytes(), "The assistant must only propose edits")
        self.cli("check", "--bundle", bundle, "--project", self.work)
        self.ctx.run("git", "init", "--quiet", self.work)
        self.ctx.run("git", "apply", "--check", review / "changes.patch", cwd=self.work)
        self.ctx.run("git", "apply", review / "changes.patch", cwd=self.work)
        self.cli("check", "--bundle", bundle, "--project", self.work, failure=True)
        after_report = self.work / "after.json"
        after, _ = self.compile(source, "after", plugin=f"mode=ANALYZE json={after_report}")
        self.assertEqual(original_output, self.execute(after, "Consumer").stdout)
        self.assertEqual("AI_CONSUMER_OK\n", original_output)
        self.assertEqual([], json.loads(after_report.read_text()))

    def test_all_compiler_rules_can_be_explained_without_proposing_edits(self):
        source = self.fixture("Diagnostics.java")
        report = self.work / "analysis.json"
        self.compile(source, plugin=f"mode=ANALYZE json={report}")
        bundle = self.work / "bundle.json"
        self.cli("prepare", "--project", self.work, "--report", report, "--output", bundle)
        data = json.loads(bundle.read_text())
        self.assertEqual(8, len({f["ruleId"] for f in data["findings"]}))
        proposal = {"summary": "Profile before changing recommendation-only cases.", "suggestions": [
            {"findingIds": [f["id"]], "explanation": f["message"],
             "risks": ["The report alone does not prove a change is beneficial."],
             "validation": ["Profile the application and add representative benchmarks."], "edits": []}
            for f in data["findings"]]}
        response = self.source("response.json", json.dumps(proposal))
        review = self.work / "review"
        self.cli("suggest", "--bundle", bundle, "--response", response, "--output", review)
        self.assertEqual("", (review / "changes.patch").read_text())
        self.assertEqual(len(data["findings"]), len(json.loads((review / "suggestions.json").read_text())["suggestions"]))
