import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Notes(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.script = Path(__file__).resolve().parents[1] / "skills/junshizaima/scripts/memory.py"

    def run_note(self, *args, data="", ok=True):
        p = subprocess.run([sys.executable, str(self.script), *args], text=True,
                           input=data, capture_output=True,
                           env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)))
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return json.loads(p.stdout) if ok else None

    def test_default_and_missing(self):
        for action in ("read", "save", "delete"):
            self.run_note(action, "voice", ok=False)
        self.assertIsNone(self.run_note("read", "voice", "--confirmed")["note"])
        self.assertFalse((self.home / ".junshizaima").exists())

    def test_scope_and_conflict(self):
        def save(scope, text, rev="0", ok=True):
            return self.run_note("save", scope, "--confirmed", "--revision", rev, data=text, ok=ok)
        a = save("person:云", "初次见面")["revision"]
        save("person:雨", "只约了时间")
        save("voice", "不用表情")
        save("persona", "C")
        b = save("person:云", "取消", a)["revision"]
        save("person:云", "旧资料", a, ok=False)
        self.run_note("delete", "person:云", "--confirmed", "--revision", a, ok=False)
        self.assertEqual(self.run_note("read", "person:云", "--confirmed")["note"], "取消")
        self.run_note("delete", "person:云", "--confirmed", "--revision", b)
        for scope, note in [("person:云", None), ("person:雨", "只约了时间"),
                            ("voice", "不用表情"), ("persona", "C")]:
            self.assertEqual(self.run_note("read", scope, "--confirmed")["note"], note)

    def test_reject_invalid_inputs(self):
        for scope, note in [("person:../escape", "x"), ("voice", "a\nb"),
                            ("voice", "x"*501), ("persona", "Z"), ("person:", "x")]:
            self.run_note("save", scope, "--confirmed", "--revision", "0", data=note, ok=False)
        self.assertFalse((self.home / ".junshizaima").exists())
