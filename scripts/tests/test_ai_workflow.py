"""Offline contract and real CLI/HTTP tests. Never contacts a remote model."""
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from jopt_ai.provider import request_proposal
from jopt_ai.workflow import (MAX_FILE, WorkflowError, check_sources, load_bundle,
                              parse_json, patch_text, prepare, save_bundle, validate_proposal)


class AIWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.source = self.project / "Example.java"
        self.source.write_text("class Example { static int value() { Integer n = 7; return n; } }\n")
        self.report = self.root / "report.json"
        self.finding = {"source": self.source.as_uri(), "line": 1, "ruleId": "JO001",
                        "strategy": "BALANCED", "status": "OPPORTUNITY",
                        "message": "Wrapper local", "correction": "Consider primitive storage"}
        self.write_report([self.finding])
        self.bundle = prepare(self.project, [self.report])
        self.bundle_path = self.root / "bundle.json"
        save_bundle(self.bundle, self.bundle_path)
        self.proposal = {"summary": "Review primitive storage.", "suggestions": [{
            "findingIds": ["F0001"], "explanation": "This initialized local does not require null.",
            "risks": ["Check that nullable values are never assigned."],
            "validation": ["Run application tests and compare a representative JMH benchmark."],
            "edits": [{"path": "Example.java", "original": "Integer n = 7;", "replacement": "int n = 7;"}],
        }]}

    def write_report(self, findings):
        self.report.write_text(json.dumps(findings))

    def cli(self, *args, ok=True):
        env = dict(os.environ, JOPT_TEST_API_KEY="test-only-token")
        result = subprocess.run([sys.executable, str(SCRIPTS / "jopt_ai.py"), *map(str, args)],
                                capture_output=True, text=True, env=env, timeout=15)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        self.assertNotIn("test-only-token", result.stdout + result.stderr)
        return result

    def offline(self, proposal, name="review", ok=True):
        response = self.root / (name + ".json")
        response.write_text(json.dumps(proposal))
        return self.cli("suggest", "--bundle", self.bundle_path, "--response", response,
                        "--output", self.root / name, ok=ok)

    def server(self, response, status=200):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(status)
                if status == 302:
                    self.send_header("Location", "/redirected")
                self.end_headers()
                self.wfile.write(json.dumps(response).encode())
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def close():
            server.shutdown(); server.server_close(); thread.join()
        self.addCleanup(close)
        return f"http://127.0.0.1:{server.server_port}/v1/responses", requests

    def envelope(self, proposal=None):
        return {"status": "completed", "output": [{"type": "message", "role": "assistant", "status": "completed",
                  "content": [{"type": "output_text", "text": json.dumps(proposal or self.proposal)}]}]}

    def test_prepare_cli_deduplicates_reports_and_selects_only_referenced_files(self):
        (self.project / "Unrelated.java").write_text("class Unrelated {}")
        output = self.root / "prepared.json"
        self.cli("prepare", "--project", self.project, "--report", self.report,
                 "--report", self.report, "--output", output)
        self.assertEqual(self.bundle, load_bundle(output))
        self.assertNotIn(str(self.project), output.read_text())

    def test_prepare_rejects_outside_project_traversal_and_remote_uris(self):
        outside = self.root / "Outside.java"; outside.write_text("class Outside {}")
        for value in (outside.as_uri(), "../Outside.java", "https://example.com/A.java", "file://remote/A.java"):
            with self.subTest(value=value):
                self.write_report([dict(self.finding, source=value)])
                with self.assertRaises(WorkflowError):
                    prepare(self.project, [self.report])

    def test_prepare_rejects_symlinks(self):
        alias = self.project / "Alias.java"
        alias.symlink_to(self.source)
        self.write_report([dict(self.finding, source=alias.as_uri())])
        with self.assertRaisesRegex(WorkflowError, "Symlink"):
            prepare(self.project, [self.report])

    def test_invalid_reports_and_size_limits(self):
        for item in (dict(self.finding, line=0), dict(self.finding, line=True),
                     dict(self.finding, line=2), dict(self.finding, status="APPLIED"),
                     dict(self.finding, ruleId="unknown"), dict(self.finding, extra=True)):
            with self.subTest(item=item):
                self.write_report([item])
                with self.assertRaises(WorkflowError):
                    prepare(self.project, [self.report])
        self.write_report([self.finding] * 101)
        with self.assertRaises(WorkflowError):
            prepare(self.project, [self.report])
        self.write_report([self.finding])
        self.source.write_text("x" * (MAX_FILE + 1))
        with self.assertRaises(WorkflowError):
            prepare(self.project, [self.report])

    def test_duplicate_json_keys_invalid_constants_and_malformed_json(self):
        for text in ('{"x": 1, "x": 2}', '{"x": NaN}', "broken"):
            with self.assertRaises(WorkflowError):
                parse_json(text)

    def test_bundle_tampering_and_unreferenced_sources(self):
        invalid = copy.deepcopy(self.bundle)
        invalid["files"][0]["content"] += "// new"
        self.bundle_path.write_text(json.dumps(invalid))
        with self.assertRaisesRegex(WorkflowError, "hash"):
            load_bundle(self.bundle_path)
        invalid = copy.deepcopy(self.bundle)
        invalid["findings"] = []
        self.bundle_path.write_text(json.dumps(invalid))
        with self.assertRaisesRegex(WorkflowError, "unreferenced"):
            load_bundle(self.bundle_path)

    def test_check_cli_detects_stale_and_missing_sources(self):
        self.cli("check", "--bundle", self.bundle_path, "--project", self.project)
        self.source.write_text("class Example {}\n")
        result = self.cli("check", "--bundle", self.bundle_path, "--project", self.project, ok=False)
        self.assertIn("Source changed", result.stderr)
        self.source.unlink()
        with self.assertRaises(WorkflowError):
            check_sources(self.bundle, self.project)

    def test_offline_review_never_changes_source_and_patch_applies(self):
        before = self.source.read_bytes()
        self.offline(self.proposal)
        output = self.root / "review"
        self.assertEqual(before, self.source.read_bytes())
        self.assertIn("JO001 at Example.java:1", (output / "review.md").read_text())
        self.assertEqual("offline", json.loads((output / "metadata.json").read_text())["mode"])
        subprocess.run(["git", "apply", "--check", str(output / "changes.patch")], cwd=self.project, check=True, capture_output=True)
        subprocess.run(["git", "apply", str(output / "changes.patch")], cwd=self.project, check=True, capture_output=True)
        self.assertIn("int n = 7;", self.source.read_text())

    def test_patch_unicode_spaces_crlf_and_missing_final_newline(self):
        for index, ending in enumerate(("\n", "\r\n", "")):
            name = f'π quoted " name {index}.java'
            source = self.project / name
            content = 'class Example { Integer n = 7; String label = "π\u2028text"; }' + ending
            source.write_bytes(content.encode())
            self.write_report([dict(self.finding, source=source.as_uri())])
            bundle = prepare(self.project, [self.report])
            proposal = copy.deepcopy(self.proposal)
            proposal["suggestions"][0]["edits"][0]["path"] = name
            updated = validate_proposal(bundle, proposal)
            patch_file = self.root / f"{index}.patch"
            patch_file.write_bytes(patch_text(bundle, updated).encode())
            subprocess.run(["git", "apply", str(patch_file)], cwd=self.project, check=True, capture_output=True)
            self.assertEqual(updated[name].encode(), source.read_bytes())

    def test_explanations_without_edits_are_supported(self):
        self.proposal["suggestions"][0]["edits"] = []
        self.offline(self.proposal)
        self.assertEqual("", (self.root / "review/changes.patch").read_text())

    def test_invalid_references_edits_overlap_and_coverage_fail_closed(self):
        invalid = []
        for field, value in (("path", "../Example.java"), ("path", "Other.java"),
                             ("original", "absent"), ("original", "n"), ("replacement", "Integer n = 7;")):
            proposal = copy.deepcopy(self.proposal)
            proposal["suggestions"][0]["edits"][0][field] = value
            invalid.append(proposal)
        for field, value in (("findingIds", ["F9999"]), ("findingIds", ["F0001", "F0001"]),
                             ("risks", []), ("validation", [])):
            proposal = copy.deepcopy(self.proposal); proposal["suggestions"][0][field] = value; invalid.append(proposal)
        proposal = copy.deepcopy(self.proposal)
        proposal["suggestions"][0]["edits"] *= 2
        invalid.extend((proposal, {"summary": "Ignored", "suggestions": []}))
        for index, proposal in enumerate(invalid):
            with self.subTest(index=index):
                self.offline(proposal, f"invalid{index}", ok=False)
                self.assertFalse((self.root / f"invalid{index}").exists())

    def test_output_overwrites_and_symlink_parents_are_rejected(self):
        self.offline(self.proposal)
        result = self.cli("suggest", "--bundle", self.bundle_path, "--model", "unused",
                          "--output", self.root / "review", ok=False)
        self.assertIn("Output already exists", result.stderr)
        with self.assertRaises(WorkflowError):
            save_bundle(self.bundle, self.bundle_path)
        alias = self.root / "alias"; alias.symlink_to(self.project, target_is_directory=True)
        with self.assertRaises(WorkflowError):
            save_bundle(self.bundle, alias / "new.json")

    def test_empty_report_needs_no_credentials_or_model(self):
        empty = self.root / "empty.json"
        save_bundle({"version": 1, "findings": [], "files": []}, empty)
        self.cli("suggest", "--bundle", empty, "--output", self.root / "empty-review")
        self.assertEqual("", (self.root / "empty-review/changes.patch").read_text())

    def test_responses_api_round_trip_and_request_contract(self):
        endpoint, requests = self.server(self.envelope())
        self.cli("suggest", "--bundle", self.bundle_path, "--model", "test-model", "--endpoint", endpoint,
                 "--api-key-env", "JOPT_TEST_API_KEY", "--output", self.root / "api-review")
        self.assertEqual(1, len(requests))
        path, headers, payload = requests[0]
        self.assertEqual("/v1/responses", path)
        self.assertEqual("Bearer test-only-token", headers["Authorization"])
        self.assertFalse(payload["store"])
        self.assertNotIn("tools", payload)
        self.assertEqual(self.bundle, json.loads(payload["input"]))
        self.assertTrue(payload["text"]["format"]["strict"])
        self.assertEqual("json_schema", payload["text"]["format"]["type"])
        for file in (self.root / "api-review").iterdir():
            self.assertNotIn("test-only-token", file.read_text())

    def test_refusal_incomplete_malformed_and_invalid_provider_output(self):
        refused = self.envelope()
        refused["output"][0]["content"] = [{"type": "refusal", "refusal": "No"}]
        malformed = self.envelope(); malformed["output"][0]["content"][0]["text"] = "not json"
        unknown = copy.deepcopy(self.proposal); unknown["suggestions"][0]["edits"][0]["path"] = "other.java"
        for index, response in enumerate((refused, {"status": "incomplete"}, malformed, self.envelope(unknown),
                                          {"status": "completed", "output": []})):
            endpoint, _ = self.server(response)
            self.cli("suggest", "--bundle", self.bundle_path, "--model", "test", "--endpoint", endpoint,
                     "--api-key-env", "JOPT_TEST_API_KEY", "--output", self.root / f"failure{index}", ok=False)
            self.assertFalse((self.root / f"failure{index}").exists())

    def test_http_errors_and_redirects_do_not_retry_or_echo_provider_body(self):
        for status in (401, 429, 500, 302):
            endpoint, requests = self.server({"secret": "test-only-token"}, status)
            result = self.cli("suggest", "--bundle", self.bundle_path, "--model", "test", "--endpoint", endpoint,
                              "--api-key-env", "JOPT_TEST_API_KEY", "--output", self.root / f"http{status}", ok=False)
            self.assertIn(f"HTTP {status}", result.stderr)
            self.assertEqual(1, len(requests))

    def test_endpoint_credentials_and_timeout_validation(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(WorkflowError, "OPENAI_API_KEY"):
                request_proposal(self.bundle, "test")
        for endpoint in ("http://example.com/v1/responses", "https://user:password@example.com/api", "file:///tmp/api"):
            with self.assertRaises(WorkflowError):
                request_proposal(self.bundle, "test", endpoint)
        with patch("jopt_ai.provider.build_opener") as opener:
            opener.return_value.open.side_effect = TimeoutError()
            with self.assertRaisesRegex(WorkflowError, "timed out"):
                request_proposal(self.bundle, "test", "http://127.0.0.1:1/v1/responses")


if __name__ == "__main__":
    unittest.main()
