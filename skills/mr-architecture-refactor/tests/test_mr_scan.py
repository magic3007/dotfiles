import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL / "evals"))

import fixture  # noqa: E402
import mr_scan  # noqa: E402


class ScanFixtureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def build(self, kind: str) -> str:
        root = Path(self.tmp.name) / kind
        fixture.build(kind, root)
        return str(root)

    def test_python_mr_leads(self):
        report = mr_scan.scan(self.build("py"), None, "HEAD")
        channel = next(d for d in report.discriminators if d["key"] == "channel")
        self.assertEqual(channel["files"], ["notifier/preferences.py", "notifier/service.py"])
        self.assertEqual([p["name"] for p in report.flag_parameters], ["is_slack"])
        kinds = {d["kind"] for d in report.defensive}
        self.assertTrue({"broad except", "swallowed error", "debug output"} <= kinds)
        self.assertEqual(report.test_files, ["tests/test_sms.py"])
        self.assertEqual([b["file"] for b in report.branches_added_to_existing], ["notifier/service.py"])

    def test_typescript_mr_leads(self):
        report = mr_scan.scan(self.build("ts"), None, "HEAD")
        kind = next(d for d in report.discriminators if d["key"] == "type")
        self.assertEqual(kind["values"], ["bogo", "fixed", "percent"])
        self.assertEqual(len(kind["files"]), 3)
        self.assertEqual([p["name"] for p in report.flag_parameters], ["isMember"])
        kinds = {d["kind"] for d in report.defensive}
        self.assertTrue({"swallowed error", "type escape", "debug output"} <= kinds)

    def test_base_is_merge_base_with_target_not_target_tip(self):
        repo = self.build("py")
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "switch", "-q", "master"], cwd=repo, check=True)
        Path(repo, "notifier/unrelated.py").write_text("def other(kind):\n    if kind == 'x':\n        return 1\n")
        subprocess.run([*git, "add", "-A"], cwd=repo, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "unrelated"], cwd=repo, check=True)
        subprocess.run(["git", "switch", "-q", "feat/sms-slack"], cwd=repo, check=True)
        report = mr_scan.scan(repo, None, "HEAD")
        self.assertNotIn("notifier/unrelated.py", [f["path"] for f in report.files])


if __name__ == "__main__":
    unittest.main()
