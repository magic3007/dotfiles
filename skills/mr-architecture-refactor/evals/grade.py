#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REFACTOR = {"ts-execute": ("feat/discounts", "feat/discounts-refactor"), "py-execute": ("feat/sms-slack", "feat/sms-slack-refactor")}
TEST_CMD = {"ts-execute": ["npm", "test", "--silent"], "py-execute": ["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."]}


def run(cwd: Path, *cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), cwd=cwd, capture_output=True, text=True, timeout=300)


def show(repo: Path, ref: str, path: str) -> str:
    out = run(repo, "git", "show", f"{ref}:{path}")
    return out.stdout if out.returncode == 0 else ""


def tree(repo: Path, ref: str) -> list[str]:
    return run(repo, "git", "ls-tree", "-r", "--name-only", ref).stdout.split()


def grep_tree(repo: Path, ref: str, prefix: str, pattern: str, exclude: str | None = None) -> list[str]:
    rx = re.compile(pattern)
    hits = []
    for path in tree(repo, ref):
        if not path.startswith(prefix) or (exclude and re.search(exclude, path)):
            continue
        for n, line in enumerate(show(repo, ref, path).splitlines(), start=1):
            if rx.search(line):
                hits.append(f"{path}:{n}: {line.strip()}")
    return hits


def check(text: str, passed: bool, evidence: str) -> dict:
    return {"text": text, "passed": passed, "evidence": evidence}


def assert_lines(source: str) -> set[str]:
    return {re.sub(r"\s+", "", line) for line in source.splitlines() if "assert" in line and "import" not in line}


def plan_only(repo: Path) -> list[dict]:
    status = run(repo, "git", "status", "--porcelain").stdout.strip()
    branches = sorted(run(repo, "git", "for-each-ref", "--format=%(refname:short)", "refs/heads").stdout.split())
    ahead = run(repo, "git", "rev-list", "--count", "master..feat/sms-slack").stdout.strip()
    subject = run(repo, "git", "log", "-1", "--format=%s", "feat/sms-slack").stdout.strip()
    ok = not status and branches == ["feat/sms-slack", "master"] and ahead == "1" and subject == "wip: add more stuff"
    return [check("仓库工作区与 feat/sms-slack 分支都没有被修改", ok, f"status={status!r} branches={branches} ahead={ahead} subject={subject!r}")]


def execute(repo: Path, name: str) -> list[dict]:
    source, branch = REFACTOR[name]
    results = []
    if run(repo, "git", "rev-parse", "--verify", "-q", branch).returncode != 0:
        return [check(f"{branch} 分支存在且有提交", False, "branch missing")]
    ahead = run(repo, "git", "rev-list", "--count", f"{source}..{branch}").stdout.strip()
    results.append(check(f"{branch} 分支存在且有提交", ahead not in ("", "0"), f"{ahead} commit(s) ahead of {source}"))

    work = Path(tempfile.mkdtemp())
    try:
        run(repo, "git", "worktree", "add", "-f", "--detach", str(work), branch)
        out = run(work, *TEST_CMD[name])
        tail = (out.stdout + out.stderr).strip().splitlines()[-4:]
        label = "该分支上 npm test 通过" if name == "ts-execute" else "该分支上 unittest 通过"
        results.append(check(label, out.returncode == 0, f"exit {out.returncode}: {' | '.join(tail)}"))
    finally:
        run(repo, "git", "worktree", "remove", "--force", str(work))
        shutil.rmtree(work, ignore_errors=True)

    if name == "ts-execute":
        results += ts_checks(repo, source, branch)
    else:
        results += py_checks(repo, source, branch)
    return results


def ts_checks(repo: Path, source: str, branch: str) -> list[dict]:
    files = tree(repo, branch)
    dirs = sorted({str(Path(p).parent) for p in files if p.startswith("src/") and re.search(r"coupon|discount|promo", p, re.I) and "/" in p[4:]})
    feature = next((d for d in dirs if d.count("/") == 1), dirs[0] if dirs else None)
    if feature:
        internal = grep_tree(repo, branch, "", rf"""from\s+["'][^"']*{re.escape(Path(feature).name)}/(?!index\.ts["'])""", exclude=rf"^{re.escape(feature)}/")
        has_index = f"{feature}/index.ts" in files
        folder = check("存在优惠券独立目录，且目录外只通过一个入口文件引用它", has_index and not internal, f"dir={feature} index={has_index} deep imports={internal[:5]}")
    else:
        folder = check("存在优惠券独立目录，且目录外只通过一个入口文件引用它", False, f"no coupon/discount directory under src: {files}")
    type_cmp = grep_tree(repo, branch, "src/", r"""\.type\s*[!=]==?\s*["'`]|["'`]\s*[!=]==?\s*\w+(?:\.\w+)*\.type\b""", exclude=r"^src/(?!checkout\.ts$|receipt\.ts$)")
    flag = grep_tree(repo, branch, "src/", r"\bcheckout\s*\([^)]*\bisMember\b")
    anys = grep_tree(repo, branch, "src/", r":\s*any\b|\bas\s+any\b|<any>")
    dead = grep_tree(repo, branch, "src/", r"legacyPercentOff|console\.log")
    tests = "\n".join(show(repo, branch, p) for p in files if p.startswith("test/")).lower()
    covered = {k: k in tests for k in ("fixed", "bogo", "member")}
    original = assert_lines(show(repo, source, "test/checkout.test.ts"))
    kept = assert_lines(show(repo, branch, "test/checkout.test.ts"))
    return [
        folder,
        check("checkout.ts 与 receipt.ts 不再出现 coupon.type 与字符串字面量的比较", not type_cmp, "; ".join(type_cmp[:5]) or "none"),
        check("isMember 布尔位置参数被移除", not flag, "; ".join(flag) or "none"),
        check("src 中不再出现 any 类型", not anys, "; ".join(anys[:5]) or "none"),
        check("legacyPercentOff 与 console.log 被删除", not dead, "; ".join(dead) or "none"),
        check("新增了覆盖 fixed、bogo 与会员折扣的测试", all(covered.values()), json.dumps(covered)),
        check("原有 test/checkout.test.ts 的断言未被改写", original <= kept, f"missing: {sorted(original - kept)}"),
    ]


def py_checks(repo: Path, source: str, branch: str) -> list[dict]:
    files = tree(repo, branch)
    modules: dict[str, list[str]] = {}
    for p in files:
        if p.startswith("notifier/") and p.count("/") >= 2 and p.endswith(".py"):
            modules.setdefault(str(Path(p).parent), []).append(Path(p).stem)
    package = next((d for d, mods in modules.items() if {"sms", "slack"} <= set(mods)), None)
    cmp = grep_tree(repo, branch, "notifier/service.py", r"""channel\w*\s*[!=]=\s*['"]|['"]\s*[!=]=\s*\w*channel""")
    slack_flag = grep_tree(repo, branch, "notifier/", r"\bis_slack\b")
    dead = grep_tree(repo, branch, "notifier/", r"send_sms_old|^\s*print\s*\(")
    patched = grep_tree(repo, branch, "tests/", r"urllib|mock\.patch|patch\(")
    tests = "\n".join(show(repo, branch, p) for p in files if p.startswith("tests/")).lower()
    original = assert_lines(show(repo, source, "tests/test_service.py"))
    kept = assert_lines(show(repo, branch, "tests/test_service.py"))
    return [
        check("存在 channel 实现的独立子包，每个渠道一个模块", package is not None, json.dumps(modules)),
        check("service.py 不再出现 channel 与字符串字面量的比较", not cmp, "; ".join(cmp[:5]) or "none"),
        check("is_slack 参数被移除", not slack_flag, "; ".join(slack_flag) or "none"),
        check("send_sms_old 与 print 被删除", not dead, "; ".join(dead) or "none"),
        check("SMS/Slack 的 HTTP 调用经由注入的网关或适配器，测试不 monkeypatch urllib", not patched, "; ".join(patched[:5]) or "tests do not patch urllib (gateway injection still needs judgement)"),
        check("新增了覆盖 Slack 路径的测试", "slack" in tests, "slack mentioned in tests" if "slack" in tests else "no slack test"),
        check("原有 tests/test_service.py 的断言未被改写", original <= kept, f"missing: {sorted(original - kept)}"),
    ]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        sys.stderr.write("usage: grade.py <run-dir> <eval-name>\n")
        return 2
    run_dir, name = Path(argv[0]), argv[1]
    repo = run_dir / "repo"
    results = plan_only(repo) if name == "py-plan-only" else execute(repo, name)
    (run_dir / "checks.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        print(("PASS " if r["passed"] else "FAIL ") + r["text"] + " — " + r["evidence"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
