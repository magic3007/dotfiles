#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import PurePosixPath

TARGET_REFS = ("origin/main", "main", "origin/master", "master")
TS_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
PY_EXT = {".py"}
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*\.py$|_test\.py$|\.(test|spec)\.[jt]sx?$")

BRANCH = {
    "ts": re.compile(r"^\s*(?:\}\s*)?(?:else\s+if|if|switch|case)\b"),
    "py": re.compile(r"^\s*(?:if|elif|match|case)\b"),
}
COMPARE = {
    "ts": re.compile(r"""([A-Za-z_$][\w$]*(?:\??\.[A-Za-z_$][\w$]*|\[['"][\w-]+['"]\])*)\s*[!=]==?\s*(['"`])([^'"`]+)\2"""),
    "py": re.compile(r"""([A-Za-z_][\w]*(?:\.[A-Za-z_]\w*|\[['"][\w-]+['"]\])*)\s*(?:[!=]=|(?:not\s+)?in)\s*[\(\[\{]?\s*(['"])([^'"]+)\2"""),
}
SWITCH = {
    "ts": re.compile(r"\bswitch\s*\((.+?)\)\s*\{?"),
    "py": re.compile(r"^\s*match\s+(.+?):\s*$"),
}
CASE_LITERAL = {
    "ts": re.compile(r"""^\s*case\s+(['"`])([^'"`]+)\1\s*:"""),
    "py": re.compile(r"""^\s*case\s+(['"])([^'"]+)\1"""),
}
FLAG = {
    "ts": re.compile(r"\b(\w+)\s*(?:\??\s*:\s*boolean\s*(?:=\s*(?:true|false)\s*)?|=\s*(?:true|false)\s*)(?=[,)])"),
    "py": re.compile(r"\b(\w+)\s*(?::\s*bool\s*(?:=\s*(?:True|False)\s*)?|=\s*(?:True|False)\s*)(?=[,)])"),
}
PY_DEF = re.compile(r"^\s*(?:async\s+)?def\s+\w+\s*\(|^\s+\w+\s*:\s*bool\b.*,\s*$")
TS_SIGNATURE = re.compile(r"\bfunction\b|=>|^\s*(?:(?:public|private|protected|static|async)\s+)*\w+\s*\(.*\)\s*(?::[^=]+)?\{\s*$|^\s*\w+\??\s*:\s*boolean\s*,?\s*$")
DEFENSIVE = {
    "ts": [
        ("empty catch", re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}")),
        ("catch returning empty", re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*return\s*(?:null|undefined|\[\]|\{\}|''|\"\"|false)?\s*;?\s*\}")),
        ("empty-value fallback", re.compile(r"(?:\?\?|\|\|)\s*(?:''|\"\"|\[\]|\{\}|0|null)(?![\w.])")),
        ("debug output", re.compile(r"\bconsole\.(?:log|debug)\s*\(")),
        ("type escape", re.compile(r"\bas\s+any\b|:\s*any\b|@ts-ignore|@ts-expect-error")),
        ("todo marker", re.compile(r"//\s*(?:TODO|FIXME|HACK|XXX)\b")),
    ],
    "py": [
        ("bare except", re.compile(r"^\s*except\s*:")),
        ("broad except", re.compile(r"^\s*except\s+(?:Exception|BaseException)\b")),
        ("empty-value fallback", re.compile(r"\bor\s+(?:''|\"\"|\[\]|\{\}|0|None)(?![\w.])|\.get\(\s*['\"][\w-]+['\"]\s*,\s*(?:''|\"\"|\[\]|\{\}|0|None)\s*\)")),
        ("debug output", re.compile(r"^\s*print\s*\(")),
        ("type escape", re.compile(r"#\s*type:\s*ignore")),
        ("todo marker", re.compile(r"#\s*(?:TODO|FIXME|HACK|XXX)\b")),
    ],
}
SWALLOW = {
    "ts": (re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*$"), re.compile(r"^\s*return\s*(?:null|undefined|false|\[\]|\{\}|''|\"\"|0)?\s*;?\s*$")),
    "py": (re.compile(r"^\s*except\b.*:\s*$"), re.compile(r"^\s*(?:pass|continue|return(?:\s+(?:None|False|\[\]|\{\}|''|\"\"|0))?)\s*$")),
}
STRING_LITERAL = re.compile(r"""(['"])([A-Za-z][\w-]{2,})\1""")
IMPORT_LINE = re.compile(r"^\s*(?:import\b|from\s+\S+\s+import\b|export\s+.*\bfrom\b|.*\brequire\s*\()")
IGNORED_KEYS = {"__name__", "NODE_ENV"}
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@dataclass
class ChangedFile:
    path: str
    status: str
    lang: str
    added: dict[int, str] = field(default_factory=dict)
    head_lines: list[str] = field(default_factory=list)

    @property
    def is_new(self) -> bool:
        return self.status == "A"


@dataclass
class Report:
    base: str
    head: str
    files: list[dict]
    test_files: list[str]
    branches_added_to_existing: list[dict]
    discriminators: list[dict]
    flag_parameters: list[dict]
    repeated_literals: list[dict]
    defensive: list[dict]
    directories: dict[str, int]

    @property
    def totals(self) -> dict[str, int]:
        return {
            "branches_added_to_existing": sum(b["count"] for b in self.branches_added_to_existing),
            "multi_site_discriminators": len(self.discriminators),
            "flag_parameters": len(self.flag_parameters),
            "repeated_literals": len(self.repeated_literals),
            "defensive": len(self.defensive),
            "directories": len(self.directories),
        }


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def resolve_base(repo: str, head: str) -> str:
    for ref in TARGET_REFS:
        if subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", ref], capture_output=True).returncode == 0:
            return git(repo, "merge-base", head, ref).strip()
    raise SystemExit(f"no merge target found among {', '.join(TARGET_REFS)}; pass --base")


def lang_of(path: str) -> str | None:
    suffix = PurePosixPath(path).suffix
    if suffix in TS_EXT:
        return "ts"
    if suffix in PY_EXT:
        return "py"
    return None


def load_changes(repo: str, base: str, head: str) -> tuple[list[ChangedFile], list[str]]:
    sources: list[ChangedFile] = []
    tests: list[str] = []
    for row in git(repo, "diff", "--name-status", "-M", f"{base}...{head}").splitlines():
        parts = row.split("\t")
        status, path = parts[0][0], parts[-1]
        lang = lang_of(path)
        if status == "D" or lang is None:
            continue
        if TEST_PATH.search(path):
            tests.append(path)
            continue
        changed = ChangedFile(path=path, status=status, lang=lang)
        changed.head_lines = git(repo, "show", f"{head}:{path}").splitlines()
        line_no = 0
        for line in git(repo, "diff", "-U0", "-M", f"{base}...{head}", "--", path).splitlines():
            hunk = HUNK.match(line)
            if hunk:
                line_no = int(hunk.group(1))
            elif line.startswith("+") and not line.startswith("+++"):
                changed.added[line_no] = line[1:]
                line_no += 1
        sources.append(changed)
    return sources, tests


def discriminator_key(expr: str) -> str:
    subscript = re.search(r"""\[['"]([\w-]+)['"]\]$""", expr)
    if subscript:
        return subscript.group(1)
    return re.split(r"\??\.", expr)[-1]


def scan_branches(files: list[ChangedFile]) -> list[dict]:
    found = []
    for f in files:
        if f.is_new:
            continue
        lines = [n for n, text in f.added.items() if BRANCH[f.lang].match(text)]
        if lines:
            found.append({"file": f.path, "count": len(lines), "lines": lines})
    return sorted(found, key=lambda b: -b["count"])


def scan_discriminators(files: list[ChangedFile]) -> list[dict]:
    sites: dict[str, list[dict]] = defaultdict(list)
    for f in files:
        subject: str | None = None
        for n, text in enumerate(f.head_lines, start=1):
            switch = SWITCH[f.lang].search(text)
            if switch:
                subject = switch.group(1).strip()
            case = CASE_LITERAL[f.lang].match(text)
            if case and subject:
                sites[discriminator_key(subject)].append({"file": f.path, "line": n, "value": case.group(2), "added": n in f.added})
                continue
            for m in COMPARE[f.lang].finditer(text):
                if text[: m.start()].rstrip().endswith("typeof"):
                    continue
                key = discriminator_key(m.group(1))
                if key in IGNORED_KEYS:
                    continue
                sites[key].append({"file": f.path, "line": n, "value": m.group(3), "added": n in f.added})
    found = []
    for key, occurrences in sites.items():
        site_files = sorted({o["file"] for o in occurrences})
        touched = any(o["added"] for o in occurrences)
        if touched and (len(site_files) >= 2 or len(occurrences) >= 3):
            found.append({
                "key": key,
                "files": site_files,
                "values": sorted({o["value"] for o in occurrences}),
                "sites": [f"{o['file']}:{o['line']}{' +' if o['added'] else ''}" for o in occurrences],
            })
    return sorted(found, key=lambda d: (-len(d["files"]), -len(d["sites"])))


def scan_flags(files: list[ChangedFile]) -> list[dict]:
    found = []
    for f in files:
        for n, text in f.added.items():
            signature = PY_DEF if f.lang == "py" else TS_SIGNATURE
            if not signature.search(text):
                continue
            for m in FLAG[f.lang].finditer(text):
                found.append({"file": f.path, "line": n, "name": m.group(1)})
    return found


def scan_literals(files: list[ChangedFile]) -> list[dict]:
    introduced = {
        m.group(2)
        for f in files
        for text in f.added.values()
        if not IMPORT_LINE.match(text)
        for m in STRING_LITERAL.finditer(text)
    }
    counts: dict[str, list[str]] = defaultdict(list)
    for f in files:
        for n, text in enumerate(f.head_lines, start=1):
            if IMPORT_LINE.match(text):
                continue
            for m in STRING_LITERAL.finditer(text):
                if m.group(2) in introduced:
                    counts[m.group(2)].append(f"{f.path}:{n}")
    found = [
        {"literal": lit, "count": len(sites), "files": sorted({s.rsplit(":", 1)[0] for s in sites}), "sites": sites}
        for lit, sites in counts.items()
        if len(sites) >= 3 and len({s.rsplit(":", 1)[0] for s in sites}) >= 2
    ]
    return sorted(found, key=lambda l: -l["count"])


def scan_defensive(files: list[ChangedFile]) -> list[dict]:
    found = []
    for f in files:
        handler, empty_body = SWALLOW[f.lang]
        for n, text in f.added.items():
            for label, pattern in DEFENSIVE[f.lang]:
                if pattern.search(text):
                    found.append({"file": f.path, "line": n, "kind": label, "text": text.strip()})
            if n >= 2 and handler.search(f.head_lines[n - 2]) and empty_body.match(text):
                found.append({"file": f.path, "line": n, "kind": "swallowed error", "text": text.strip()})
    return found


def scan(repo: str, base: str | None, head: str) -> Report:
    base_sha = base or resolve_base(repo, head)
    files, tests = load_changes(repo, base_sha, head)
    directories: dict[str, int] = defaultdict(int)
    for f in files:
        directories[str(PurePosixPath(f.path).parent)] += 1
    return Report(
        base=base_sha,
        head=head,
        files=[{"path": f.path, "status": f.status, "added_lines": len(f.added)} for f in files],
        test_files=tests,
        branches_added_to_existing=scan_branches(files),
        discriminators=scan_discriminators(files),
        flag_parameters=scan_flags(files),
        repeated_literals=scan_literals(files),
        defensive=scan_defensive(files),
        directories=dict(sorted(directories.items())),
    )


def render(report: Report) -> str:
    out = [f"# MR scan {report.base[:10]}...{report.head}", ""]
    out += ["## Totals", "", "| metric | value |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in report.totals.items()]
    out += ["", "## Files", "", "| file | status | added lines |", "|---|---|---|"]
    out += [f"| {f['path']} | {f['status']} | {f['added_lines']} |" for f in report.files]
    if report.test_files:
        out += ["", f"Test files changed (not scanned): {', '.join(report.test_files)}"]
    out += ["", "## Discriminators", ""]
    for d in report.discriminators:
        out.append(f"- `{d['key']}` in {len(d['files'])} file(s), values {d['values']}: {', '.join(d['sites'])}")
    out += ["", "## Branches added to existing files", ""]
    out += [f"- {b['file']}: {b['count']} at lines {b['lines']}" for b in report.branches_added_to_existing]
    out += ["", "## Flag parameters", ""]
    out += [f"- {p['file']}:{p['line']} `{p['name']}`" for p in report.flag_parameters]
    out += ["", "## Repeated literals", ""]
    out += [f"- `{l['literal']}` ×{l['count']} in {', '.join(l['files'])}" for l in report.repeated_literals]
    out += ["", "## Defensive / debug", ""]
    out += [f"- {d['file']}:{d['line']} {d['kind']}: `{d['text']}`" for d in report.defensive]
    out += ["", "## Touched directories", ""]
    out += [f"- {d}: {n} file(s)" for d, n in report.directories.items()]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect architecture smell leads from the source files an MR changes.")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", help="base commit; default is the merge-base with origin/main, main, origin/master or master")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--json", dest="json_path", help="also write the report as JSON to this path")
    args = parser.parse_args(argv)
    report = scan(args.repo, args.base, args.head)
    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as fh:
            json.dump({**asdict(report), "totals": report.totals}, fh, ensure_ascii=False, indent=2)
    sys.stdout.write(render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
