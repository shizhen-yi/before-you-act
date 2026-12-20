"""Recheck a prior lookup on the host without printing either answer."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1] / "skills" / "scope-before-search"
sys.path.insert(0, str(ROOT / "scripts"))
import scope


def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


class Reuse(unittest.TestCase):
    def setUp(self):
        self.current = example("demo")
        self.saved = scope.resolve(self.current)

    def expect(self, reuse, decision="answer", saved=None):
        before = copy.deepcopy(self.current)
        old = self.saved if saved is None else saved
        snapshot = copy.deepcopy(old)
        self.assertEqual(scope.check(self.current, old), {"reuse": reuse, "decision": decision})
        self.assertEqual(before, self.current)
        self.assertEqual(snapshot, old)

    def test_same_answer(self):
        self.expect(True)

    def test_different_reader_correct_public_answer(self):
        self.current.update(audience="public", grants=[], scope="public")
        self.expect(False)
        self.assertEqual(self.current, example("public"))
        self.assertEqual(self.saved, example("saved"))

    def test_changed_text_same_id_and_changed_id_same_text(self):
        for change in [{"id": "next"}, {"text": "Updated"}, {"text": self.saved["text"] + " "}]:
            with self.subTest(change=change):
                self.current = example("demo")
                self.current["docs"][1].update(change)
                self.expect(False)

    def test_check_again_after_scope_clarification(self):
        self.current["scope"] = None
        pending = scope.resolve(self.current)
        self.expect(False, "clarify")
        self.expect(False, "clarify", pending)
        self.current["scope"] = "Northwind Support"
        self.expect(False, "answer", pending)
        self.expect(True)

    def test_revocation_and_handoff(self):
        self.current.update(grants=[], question="Use the last answer again.")
        self.expect(False, "handoff")
        self.expect(False, "handoff", scope.resolve(self.current))
        self.current["docs"] = []
        self.expect(False, "handoff")

    def test_end_date_exclusive(self):
        self.current["docs"][1]["until"] = "2026-12-19"
        self.expect(True)
        self.current["as_of"] = "2026-12-19"
        self.expect(False, "handoff")

    def test_latest_sources_disagree(self):
        self.current["docs"].append(dict(self.current["docs"][1], id="new", text="Changed"))
        self.expect(False, "handoff")

    def test_hidden_change_irrelevant(self):
        self.current["docs"][2].update(text="Something else")
        self.expect(True)

    def test_invalid_previous_output(self):
        for bad in [None, [], {}, dict(self.saved, old_note="omit"), dict(self.saved, text=None),
                    dict(self.saved, evidence=[]), dict(self.saved, evidence=["a", "b"]),
                    dict(self.saved, evidence=[False]), dict(self.saved, decision="handoff"),
                    dict(self.saved, decision="allow"), dict(self.saved, text="\ud800")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                scope.check(self.current, bad)

    def invoke(self, current, prior=None):
        with tempfile.TemporaryDirectory() as work:
            here = Path(work)
            args = [sys.executable, "-I", "-B", ROOT / "scripts/scope.py", here / "current.json"]
            args[-1].write_text(json.dumps(current), encoding="utf-8")
            if prior is not None:
                args.extend(["--check", here / "saved answer.json"])
                args[-1].write_text(prior, encoding="utf-8")
            return subprocess.run(args, capture_output=True)

    def test_cli_reports_only_verdict(self):
        for change, rc, decision in [
            ({}, 0, "answer"), ({"scope": "public"}, 1, "answer"),
            ({"scope": None}, 1, "clarify"), ({"grants": []}, 1, "handoff"),
        ]:
            with self.subTest(change=change):
                result = self.invoke(dict(self.current, **change), json.dumps(self.saved))
                expected = {"reuse": rc == 0, "decision": decision}
                self.assertEqual(result.returncode, rc)
                self.assertEqual(result.stderr, b"")
                self.assertEqual(result.stdout, (json.dumps(expected, separators=(",", ":")) + "\n").encode())

    def test_cli_rejects_duplicate_fields_and_does_not_echo_input(self):
        for bad in ["broken PRIVATE", '{"text":"PRIVATE",' + json.dumps(self.saved)[1:],
                    json.dumps(dict(self.saved, extra="PRIVATE"))]:
            result = self.invoke(self.current, bad)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"PRIVATE", result.stderr)
            self.assertNotIn(b"Northwind", result.stderr)

    def test_original_cli_unchanged(self):
        result = self.invoke(self.current)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), self.saved)


if __name__ == "__main__":
    unittest.main()
