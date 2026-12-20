"""The due phrase can be in the cited text and still need review."""

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "meeting-ownership"
sys.path.insert(0, str(ROOT / "scripts"))
from owner import check


def draft(due, *lines, ids=None):
    turns = [
        dict(id=str(i), speaker=who, text=text)
        for i, (who, text) in enumerate(lines, 1)
    ]
    doc = dict(type="M", task="send the map", turns=turns)
    evidence = ids if ids is not None else [t["id"] for t in turns]
    return doc, dict(decision="committed", owner="Lee", due=due, evidence=evidence)


class DeadlineCheck(unittest.TestCase):
    def test_bundled_drafts(self):
        for name, code, ref in [
            ("stale-due", "due_replaced", "m5"),
            ("other-due", "due_only_other_speaker", "m2"),
            ("proposed", None, None),
        ]:
            results = []
            for strict in [False, True]:
                with self.subTest(name=name, strict=strict):
                    cmd = [sys.executable, "-B", "scripts/owner.py", "examples/demo.json",
                           "--check", f"examples/{name}.json"]
                    p = subprocess.run(cmd + (["--fail-on-caution"] if strict else []),
                                       cwd=ROOT, capture_output=True)
                    self.assertEqual(p.returncode, 3 if strict and code else 0, p.stderr)
                    data = json.loads(p.stdout)
                    self.assertTrue(data["ok"])
                    self.assertEqual(data.get("cautions", []),
                                     [dict(code=code, evidence=[ref])] if code else [])
                    results.append(data)
            if len(results) == 2:
                self.assertEqual(results[0], results[1])

    def test_direction_and_uncited_change(self):
        for old, new, line in [
            ("Thursday", "Saturday", "I moved it from Thursday to Saturday."),
            ("明天", "后天", "我把明天改到后天。"),
            ("2027-02-01", "2027-02-02", "2027-02-01 was moved to 2027-02-02."),
            ("周三", "周四", "我会周四发，而不是周三。"),
            ("by Monday", "Tuesday", "I’ll send it on Tuesday instead of Monday."),
            ("Friday", "Wednesday", "Wednesday, not Friday."),
        ]:
            with self.subTest(line=line):
                doc, claim = draft(old, ("Lee", "I'll send the map " + old), ("Lee", line))
                for ids in [["1"], ["2", "1"]]:
                    claim["evidence"] = ids
                    original = copy.deepcopy((doc, claim))
                    result = check(doc, claim)
                    self.assertEqual(result.get("cautions"),
                                     [{"code": "due_replaced", "evidence": ["2"]}])
                    self.assertEqual(original, (doc, claim))
                self.assertNotIn("cautions", check(doc, dict(claim, due=new)))

    def test_explicitly_void_date(self):
        for old, line in [
            ("Monday", "Tuesday is final. Monday is no longer the deadline."),
            ("周四", "定在周三，周四已作废。"),
            ("2027-01-20", "2027-01-20 is no longer valid."),
            ("Tuesday", "Friday is our target. Wednesday is the new deadline, not Tuesday."),
        ]:
            with self.subTest(line=line):
                args = draft(old, ("Lee", "I accept. " + old), ("Lee", line))
                self.assertEqual(check(*args).get("cautions"),
                                 [dict(code="due_replaced", evidence=["2"])])

    def test_cancel_is_the_action(self):
        doc, claim = draft("周四", ("Lee", "我负责周四取消预约。"))
        doc["task"] = "取消预约"
        self.assertFalse(any(row["code"] == "due_replaced"
                             for row in check(doc, claim).get("cautions", [])))

    def test_chinese_by_date_is_not_a_precondition(self):
        for verb in ["提交", "提供", "提报"]:
            args = draft("周三", ("Lee", f"我会在周三前{verb}地图。"))
            self.assertNotIn("cautions", check(*args))
        args = draft("周三", ("Lee", "我会在周三提交，前提是李工批准。"))
        self.assertEqual(check(*args)["cautions"][0]["code"], "condition_to_verify")

    def test_range_question_and_other_speaker(self):
        for speaker, line in [
            ("Lee", "The office is open from Friday to Monday."),
            ("Lee", "Move finished. Open Friday to Monday."),
            ("Lee", "Did we change from Friday to Monday?"),
            ("Lee", "I didn't agree to move it from Friday to Monday."),
            ("Lee", "If management agrees, I'll move it from Friday to Monday."),
            ("Lee", "Sam said Monday instead of Friday."),
            ("Sam", "I'll send it Monday instead of Friday."),
        ]:
            with self.subTest(line=line):
                args = draft("Friday", ("Lee", "I'll send it Friday."), (speaker, line), ids=["1"])
                self.assertNotIn("cautions", check(*args))

    def test_multiple_changes(self):
        for final in ["Friday instead of Monday.", "I'll send it Friday."]:
            args = draft("Friday", ("Lee", "I’ll send it Friday."),
                         ("Lee", "Monday instead of Friday."), ("Lee", final),
                         ids=["3", "1", "2"])
            self.assertNotIn("cautions", check(*args))

    def test_structural_errors_and_missing_due(self):
        doc, claim = draft("周一", ("Lee", "我负责。"), ("Kai", "周一交。"), ids=["2", "1"])
        self.assertEqual(check(doc, claim).get("cautions"),
                         [dict(code="due_only_other_speaker", evidence=["2"])])
        for error in [dict(due="周二"), dict(evidence=["2"])]:
            self.assertFalse(check(doc, dict(claim, **error))["ok"])
        for change in [dict(due=None), dict(due=None, decision="pending", owner=None)]:
            result = check(doc, dict(claim, **change))
            self.assertTrue(result["ok"])
            self.assertNotIn("cautions", result)

    def test_copied_from_both_speakers(self):
        args = draft("tomorrow", ("Kai", "How about tomorrow?"), ("Lee", "I'll send it tomorrow."))
        self.assertNotIn("cautions", check(*args))
