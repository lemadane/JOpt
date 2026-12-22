"""Bounded, reviewable source bundles and deterministic proposal validation."""
import difflib
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import unquote, urlsplit

MAX_FILE = 64 * 1024
MAX_SOURCE = 512 * 1024
MAX_JSON = 2 * 1024 * 1024
MAX_FINDINGS = 100


class WorkflowError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


def digest(content):
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def read_text(path, limit=MAX_JSON):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, f"Input exceeds {limit} bytes: {path}")
    return data.decode("utf-8")


def parse_json(text):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "Duplicate JSON object key")
            value[key] = item
        return value
    def invalid_constant(_):
        raise WorkflowError("Invalid JSON constant")
    try:
        return json.loads(text, object_pairs_hook=unique,
                          parse_constant=invalid_constant)
    except (json.JSONDecodeError, RecursionError) as error:
        raise WorkflowError("Invalid JSON input") from error


def object_keys(value, keys, label):
    require(isinstance(value, dict) and set(value) == set(keys), f"Invalid {label} fields")


def string(value, label, empty=False, limit=16384):
    require(isinstance(value, str) and (empty or bool(value.strip()))
            and len(value.encode("utf-8")) <= limit and "\0" not in value,
            f"Invalid {label}")


def relative_path(value):
    string(value, "source path", limit=4096)
    path = PurePosixPath(value)
    require(not path.is_absolute() and path.as_posix() == value
            and all(part not in (".", "..") for part in path.parts)
            and not any(ord(c) < 32 or c in "\\:" for c in value)
            and path.suffix == ".java", "Expected a normalized relative .java path")
    return path


def source_path(project, relative):
    relative_path(relative)
    current = project
    for part in PurePosixPath(relative).parts:
        current = current / part
        require(not current.is_symlink(), "Symlinked sources are not supported")
    require(current.resolve().is_relative_to(project), "Source is outside the project")
    require(current.is_file(), f"Source is missing: {relative}")
    return current


def report_path(project, source):
    string(source, "finding source", limit=8192)
    uri = urlsplit(source)
    if uri.scheme:
        require(uri.scheme == "file" and uri.netloc in ("", "localhost")
                and not uri.query and not uri.fragment, "Only local file source URIs are supported")
        candidate = Path(unquote(uri.path))
    else:
        candidate = Path(source)
    if not candidate.is_absolute():
        candidate = project / candidate
    try:
        relative = candidate.relative_to(project).as_posix()
    except ValueError as error:
        raise WorkflowError("Finding source is outside the project") from error
    source_path(project, relative)
    return relative


def prepare(project, reports):
    project = Path(project).resolve(strict=True)
    require(project.is_dir(), "Project must be a directory")
    findings, sources = [], {}
    for report in reports:
        items = parse_json(read_text(report))
        require(isinstance(items, list), "Expected a JOpt compiler JSON findings array")
        for item in items:
            object_keys(item, ("source", "line", "ruleId", "strategy", "status", "message", "correction"), "finding")
            require(item["status"] == "OPPORTUNITY", "Only compiler OPPORTUNITY findings are supported")
            item = dict(item, source=report_path(project, item["source"]))
            findings.append(item)
            require(len(findings) <= MAX_FINDINGS, "At most 100 findings per bundle; narrow the report")
            if item["source"] not in sources:
                require(len(sources) < 20, "At most 20 source files per bundle")
                content = read_text(source_path(project, item["source"]), MAX_FILE)
                sources[item["source"]] = {"path": item["source"], "sha256": digest(content), "content": content}
    # Validate types before sorting fields from external reports.
    for item in findings:
        validate_finding(dict(item, id="F0001"), sources)
    findings.sort(key=lambda f: (f["source"], f["line"], f["ruleId"], f["message"], f["correction"], f["strategy"]))
    unique = []
    for item in findings:
        if not unique or item != unique[-1]:
            unique.append(item)
    bundle = {"version": 1, "findings": [dict(item, id=f"F{i:04d}") for i, item in enumerate(unique, 1)],
              "files": [sources[path] for path in sorted(sources)]}
    validate_bundle(bundle)
    return bundle


def validate_finding(item, files):
    object_keys(item, ("id", "source", "line", "ruleId", "strategy", "status", "message", "correction"), "finding")
    require(isinstance(item["id"], str) and re.fullmatch(r"F\d{4}", item["id"]), "Invalid finding ID")
    relative_path(item["source"])
    require(item["source"] in files, "Finding has no bundled source")
    require(type(item["line"]) is int and 1 <= item["line"] <= len(files[item["source"]]["content"].splitlines()),
            "Finding line is outside its source")
    require(isinstance(item["ruleId"], str) and re.fullmatch(r"JO\d{3}", item["ruleId"]), "Invalid rule ID")
    require(item["strategy"] in ("AUTO", "CPU", "MEMORY", "BALANCED", "IO")
            and item["status"] == "OPPORTUNITY", "Invalid finding strategy/status")
    string(item["message"], "finding message")
    string(item["correction"], "finding correction", empty=True)


def validate_bundle(bundle):
    object_keys(bundle, ("version", "findings", "files"), "bundle")
    require(type(bundle["version"]) is int and bundle["version"] == 1, "Unsupported bundle version")
    require(isinstance(bundle["files"], list) and len(bundle["files"]) <= 20, "Invalid bundle files")
    files = {}
    total = 0
    for item in bundle["files"]:
        object_keys(item, ("path", "sha256", "content"), "bundled file")
        relative_path(item["path"])
        require(item["path"] not in files, "Duplicate bundled path")
        string(item["content"], "source content", empty=True, limit=MAX_FILE)
        require(item["sha256"] == digest(item["content"]), "Bundled source hash mismatch")
        files[item["path"]] = item
        total += len(item["content"].encode("utf-8"))
    require(total <= MAX_SOURCE, "Bundle exceeds 512 KiB of source")
    require(isinstance(bundle["findings"], list) and len(bundle["findings"]) <= MAX_FINDINGS, "Invalid bundle findings")
    ids = set()
    for item in bundle["findings"]:
        validate_finding(item, files)
        require(item["id"] not in ids, "Duplicate finding ID")
        ids.add(item["id"])
    require(set(files) == {f["source"] for f in bundle["findings"]}, "Bundle contains unreferenced source files")
    return files


def load_bundle(path):
    bundle = parse_json(read_text(path))
    validate_bundle(bundle)
    return bundle


def check_sources(bundle, project):
    project = Path(project).resolve(strict=True)
    for path, item in validate_bundle(bundle).items():
        require(digest(read_text(source_path(project, path), MAX_FILE)) == item["sha256"],
                f"Source changed since preparation: {path}; regenerate the report and bundle")


def validate_proposal(bundle, proposal):
    files = validate_bundle(bundle)
    object_keys(proposal, ("summary", "suggestions"), "proposal")
    string(proposal["summary"], "summary")
    suggestions = proposal["suggestions"]
    require(isinstance(suggestions, list) and len(suggestions) <= MAX_FINDINGS, "Invalid suggestions")
    findings = {f["id"]: f for f in bundle["findings"]}
    covered, edits = set(), {}
    for suggestion in suggestions:
        object_keys(suggestion, ("findingIds", "explanation", "risks", "validation", "edits"), "suggestion")
        ids = suggestion["findingIds"]
        require(isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids), "Invalid finding references")
        require(len(set(ids)) == len(ids) and set(ids) <= findings.keys() and not covered.intersection(ids),
                "Unknown or repeated finding references")
        covered.update(ids)
        string(suggestion["explanation"], "explanation")
        for field in ("risks", "validation"):
            values = suggestion[field]
            require(isinstance(values, list) and 1 <= len(values) <= 20, f"Expected explicit {field}")
            for value in values:
                string(value, field)
        require(isinstance(suggestion["edits"], list) and len(suggestion["edits"]) <= 20, "Invalid edits")
        allowed = {findings[i]["source"] for i in ids}
        for edit in suggestion["edits"]:
            object_keys(edit, ("path", "original", "replacement"), "edit")
            relative_path(edit["path"])
            require(edit["path"] in allowed, "Edit is outside the referenced findings' files")
            string(edit["original"], "original text", limit=MAX_FILE)
            string(edit["replacement"], "replacement text", empty=True, limit=MAX_FILE)
            original, replacement = edit["original"], edit["replacement"]
            require(original != replacement, "Edit makes no change")
            content = files[edit["path"]]["content"]
            start = content.find(original)
            require(start >= 0 and content.find(original, start + 1) < 0,
                    "Original text must match exactly once in the bundled source")
            end = start + len(original)
            prior = edits.setdefault(edit["path"], [])
            require(all(end <= a or start >= b for a, b, _ in prior), "Overlapping edits are not supported")
            prior.append((start, end, replacement))
    require(covered == findings.keys(), "Every finding must be explained, including findings without edits")
    updated = {}
    for path, replacements in edits.items():
        content = files[path]["content"]
        for start, end, replacement in sorted(replacements, reverse=True):
            content = content[:start] + replacement + content[end:]
        require(len(content.encode("utf-8")) <= MAX_FILE * 2, "Proposed source is too large")
        updated[path] = content
    return updated


def patch_text(bundle, updated):
    files = validate_bundle(bundle)
    output = []
    def lines(content):
        # Unified patches delimit lines with LF, not Unicode separators or form feed.
        parts = content.split("\n")
        return [part + "\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])
    for path in sorted(updated):
        # Git quoted paths use byte octal escapes for non-ASCII; tab-separated
        # unified headers avoid quoting and support Unicode and spaces directly.
        for line in difflib.unified_diff(lines(files[path]["content"]), lines(updated[path]),
                                         fromfile="a/" + path + "\t", tofile="b/" + path + "\t"):
            output.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    return "".join(output)


def new_output(path, directory=False):
    path = Path(path).absolute()
    require(not path.exists() and not path.is_symlink(), "Output already exists; choose a new output path")
    require(not any(parent.is_symlink() for parent in path.parents), "Output parents must not be symlinks")
    if directory:
        path.mkdir(parents=True, exist_ok=False)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def save_bundle(bundle, output):
    path = new_output(output)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(bundle, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def save_review(bundle, proposal, output, metadata):
    updated = validate_proposal(bundle, proposal)
    patch = patch_text(bundle, updated)
    lines = ["# JOpt AI review", "", "Unverified suggestions. No source files were modified; no tests or benchmarks were run.",
             "", proposal["summary"], ""]
    findings = {f["id"]: f for f in bundle["findings"]}
    for item in proposal["suggestions"]:
        lines += ["## " + ", ".join(item["findingIds"]), ""]
        for finding_id in item["findingIds"]:
            finding = findings[finding_id]
            lines.append(f"- {finding_id}: {finding['ruleId']} at {finding['source']}:{finding['line']}")
        lines += ["", item["explanation"], "", "Risks:"]
        lines += ["- " + risk for risk in item["risks"]]
        lines += ["", "Suggested validation (not executed):"]
        lines += ["- " + validation for validation in item["validation"]]
        lines += ["", f"Proposed edits: {len(item['edits'])}", ""]
    output = new_output(output, directory=True)
    for name, content in (("suggestions.json", json.dumps(proposal, indent=2, ensure_ascii=False) + "\n"),
                          ("changes.patch", patch), ("review.md", "\n".join(lines)),
                          ("metadata.json", json.dumps(dict(metadata, bundleSha256=digest(json.dumps(bundle, sort_keys=True))), indent=2) + "\n")):
        with (output / name).open("x", encoding="utf-8", newline="") as stream:
            stream.write(content)
    return len(updated)
