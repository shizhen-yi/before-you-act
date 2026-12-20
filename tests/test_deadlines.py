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


class LaterDeadline(unittest.TestCase):
    def test_correction_without_repeating_the_old_day(self):
        for line in [
            "The deadline moved to Wednesday. I'll send it Wednesday.",
            "I’ve moved the map to Wednesday.",
            "We rescheduled it for Wednesday.",
            "New deadline: Wednesday.",
            "Moved to Wednesday.",
            "The due date is now Wednesday.",
        ]:
            for ids in [["1"], ["2", "1"]]:
                with self.subTest(line=line, ids=ids):
                    doc, claim = draft("Monday", ("Lee", "I'll send the map Monday."),
                                       ("Lee", line), ids=ids)
                    self.assertEqual(check(doc, claim).get("cautions"),
                                     [dict(code="due_replaced", evidence=["2"])])
                    current = dict(claim, due="Wednesday", evidence=["1", "2"])
                    self.assertNotIn("cautions", check(doc, current))

    def test_same_speaker_and_action_in_chinese(self):
        for line in [
            "地图延期到周四，我会周四提交。",
            "我把地图改到周四。",
            "改期至周四。",
            "截止日期调整为周四。",
        ]:
            with self.subTest(line=line):
                doc, claim = draft("周二", ("Lee", "我周二提交地图。"), ("Lee", line), ids=["1"])
                doc["task"] = "提交地图"
                self.assertEqual(check(doc, claim).get("cautions"),
                                 [dict(code="due_replaced", evidence=["2"])])

    def test_other_task_speaker_or_tentative_date(self):
        for speaker, line in [
            ("Kai", "The deadline moved to Wednesday."),
            ("Lee", "The walkthrough moved to Wednesday."),
            ("Lee", "I moved the workshop to Wednesday."),
            ("Lee", "If I get a reply, I'll move the deadline to Wednesday."),
            ("Lee", "The deadline moved to Wednesday, if the site is open."),
            ("Lee", "Has the deadline moved to Wednesday?"),
            ("Lee", "It hasn't moved to Wednesday."),
            ("Lee", "The deadline might move to Wednesday."),
            ("Lee", "Kai said the deadline moved to Wednesday."),
            ("Lee", "The deadline moved to Wednesday or Thursday."),
            ("Lee", "We'll be working from Wednesday to Friday."),
            ("Lee", "会议推迟到周三。"),
            ("Lee", "截止时间没有改到周三。"),
            ("Lee", "改期到周三可以吗？"),
            ("Lee", "改期到周三或周四。"),
            ("Lee", "截止日期可能改到周三。"),
        ]:
            with self.subTest(line=line):
                doc, claim = draft("Monday", ("Lee", "I'll send the map Monday."),
                                   (speaker, line), ids=["1"])
                self.assertNotIn("cautions", check(doc, claim))

    def test_order_and_a_return_to_the_initial_day(self):
        original = ("Lee", "I’ll send it by Monday.")
        later = ("Lee", "The deadline moved to Friday.")
        restored = ("Lee", "It moved back to Monday.")
        for turns, ids in [
            ((later, original), ["2"]),
            ((original, later, restored), ["1"]),
            ((original, later, restored), ["3", "1"]),
        ]:
            with self.subTest(turns=turns, ids=ids):
                self.assertNotIn("cautions", check(*draft("Monday", *turns, ids=ids)))
        result = check(*draft("Friday", original, later, restored, ids=["2"]))
        self.assertEqual(result.get("cautions"), [dict(code="due_replaced", evidence=["3"])])

    def test_only_revise_a_specific_day(self):
        for date in ["next sprint", "end of the month"]:
            doc, claim = draft(date, ("Lee", f"I'll deliver {date}."), ("Lee", "Moved to Friday."))
            self.assertNotIn("cautions", check(doc, claim))

    def test_a_request_is_not_a_confirmed_change(self):
        for old, new, request in [
            ("Tuesday", "Friday", "Please move my deadline to Friday."),
            ("周二", "周五", "请把截止日期改到周五。"),
        ]:
            doc, claim = draft(old, ("Lee", "I'll send it " + old), ("Lee", request))
            for due, ids in [(old, ["1"]), (new, ["2"]), (new, ["1", "2"])]:
                with self.subTest(due=due, ids=ids):
                    result = check(doc, dict(claim, due=due, evidence=ids))
                    self.assertEqual(result.get("cautions"),
                                     [{"code": "due_change_requested", "evidence": ["2"]}])
            doc["turns"].append(dict(id="3", speaker="Lee", text="I'll send it " + old))
            self.assertNotIn("cautions", check(doc, dict(claim, evidence=["1", "3"])))

    def test_recommit_to_the_same_action(self):
        for revision in [
            "I am shifting the deadline to Tuesday.",
            "I need to reschedule. I’ll send it Tuesday.",
            "The client agreed. I'll send it Tuesday after all.",
        ]:
            with self.subTest(revision=revision):
                args = draft("Friday", ("Lee", "I'll send it Friday."), ("Lee", revision))
                self.assertEqual(check(*args).get("cautions"),
                                 [dict(code="due_replaced", evidence=["2"])])
        for other in ["I’ll print it Tuesday after all.",
                      "I will send it Tuesday after all the approvals arrive."]:
            args = draft("Friday", ("Lee", "I'll send it Friday."), ("Lee", other))
            self.assertNotIn("cautions", check(*args))

    def test_action_repeated_in_chinese(self):
        for action, expected in [("审核", True), ("发布", False)]:
            doc, claim = draft("明天", ("Lee", "明天审核。"), ("Lee", f"改期后我会在后天{action}。"))
            doc["task"] = "审核设计图"
            self.assertEqual(bool(check(doc, claim).get("cautions")), expected)

    def test_intermediate_day_after_return(self):
        lines = [("Lee", "I'll send the map by Friday."), ("Lee", "It moved to Saturday."),
                 ("Lee", "I will send it Friday after all.")]
        self.assertNotIn("cautions", check(*draft("Friday", *lines)))
        result = check(*draft("Saturday", *lines))
        self.assertEqual(result.get("cautions"), [dict(code="due_replaced", evidence=["3"])])

    def test_same_draft_with_and_without_repeating_friday(self):
        for name in ["demo", "revised"]:
            for proposal, rc in [("stale-due", 3), ("proposed", 0)]:
                with self.subTest(name=name, proposal=proposal):
                    proc = subprocess.run(
                        [sys.executable, "-B", "scripts/owner.py", f"examples/{name}.json",
                         "--check", f"examples/{proposal}.json", "--fail-on-caution"],
                        cwd=ROOT, capture_output=True,
                    )
                    self.assertEqual(proc.returncode, rc, proc.stderr)
                    report = json.loads(proc.stdout)
                    self.assertTrue(report["ok"])
                    self.assertEqual(report.get("cautions", []),
                                     [dict(code="due_replaced", evidence=["m5"])] if rc else [])

    def test_correction_marker_before_a_return(self):
        for first, line, final in [
            ("周三", "截止日改到周五。", "不对，改回周三，最终是周三。"),
            ("明天", "日期延期到后天。", "更正，日期改回明天。"),
            ("Monday", "Moved to Tuesday.", "Actually, moved back to Monday."),
            ("Monday", "Moved to Tuesday.", "Moved back to Monday."),
        ]:
            with self.subTest(final=final):
                args = draft(first, ("Lee", "I’ll send it " + first),
                             ("Lee", line), ("Lee", final), ids=["1", "2"])
                self.assertNotIn("cautions", check(*args))
