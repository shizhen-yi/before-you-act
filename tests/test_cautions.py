"""Regression checks for wording hints, separate from the frozen model study."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "meeting-ownership"
sys.path.insert(0, str(ROOT / "scripts"))
from owner import check, inspect


def meeting(*lines):
    return {
        "type": "M",
        "task": "send the meeting notes",
        "turns": [
            {"id": str(i), "speaker": who, "text": text}
            for i, (who, text) in enumerate(lines, 1)
        ],
    }


def proposal(*ids):
    return {"decision": "committed", "owner": "Mina", "due": None, "evidence": list(ids)}


class MeetingCautions(unittest.TestCase):
    def test_direct_language_has_original_shape(self):
        for text in ("I’ll send the notes Monday.", "我会明天发送说明。"):
            doc = meeting(("Mina", text))
            self.assertNotIn("cautions", inspect(doc)["turns"][0])
            self.assertEqual(check(doc, proposal("1")), {
                "ok": True,
                "checked": "structure and citation locations only",
                "cited": doc["turns"],
            })

    def test_reported_speech_preserves_the_lexical_signal(self):
        for text in ("Jo said, 'I’ll send them.'", "乔说：我会发纪要。", "乔说我来发。"):
            doc = meeting(("Mina", text))
            row = inspect(doc)["turns"][0]
            self.assertTrue(row["acceptance_signal"])
            code = "reported_speech_possible"
            self.assertEqual(row["cautions"], [{"code": code}])
            self.assertEqual(check(doc, proposal("1"))["cautions"], [
                {"code": code, "evidence": ["1"]}
            ])

    def test_suggestions_and_conditions(self):
        cases = [
            ("Jo could send the notes.", "proposal_possible"),
            ("要不让乔发？", "proposal_possible"),
            ("I'll send the notes if legal agrees.", "condition_to_verify"),
            ("如果审批通过，我会发纪要。", "condition_to_verify"),
        ]
        for text, code in cases:
            with self.subTest(text=text):
                doc = meeting(("Mina", text))
                self.assertEqual(check(doc, proposal("1"))["cautions"][0]["code"], code)

    def test_ability_and_negation_do_not_set_acceptance(self):
        for text, code in [
            ("I can send the notes.", "ability_possible"),
            ("我可以发纪要。", "ability_possible"),
            ("I can't take it.", "cited_withdrawal"),
            ("I cannot send them.", "cited_withdrawal"),
            ("I will not send them.", "cited_withdrawal"),
            ("我不负责发送。", "cited_withdrawal"),
        ]:
            with self.subTest(text=text):
                doc = meeting(("Mina", text))
                self.assertFalse(inspect(doc)["turns"][0]["acceptance_signal"])
                self.assertEqual(check(doc, proposal("1"))["cautions"][0]["code"], code)

    def test_withdrawal_even_after_acceptance_in_same_turn(self):
        for text in ("I'll send the notes. Cancel that.", "我来发。算了，我撤回。"):
            doc = meeting(("Mina", text))
            result = check(doc, proposal("1"))
            self.assertTrue(result["ok"])
            self.assertEqual(result["cautions"], [
                {"code": "cited_withdrawal", "evidence": ["1"]}
            ])

    def test_transcript_order_determines_latest_signal(self):
        refusal = ("Mina", "I can’t take it.")
        yes = ("Mina", "I'll send the notes.")
        for order in (("1", "2"), ("2", "1")):
            self.assertNotIn("cautions", check(meeting(refusal, yes), proposal(*order)))
            result = check(meeting(yes, refusal), proposal(*order))
            self.assertEqual(result["cautions"][0]["evidence"], ["2"])
            self.assertEqual([t["id"] for t in result["cited"]], list(order))

    def test_no_suppression_by_ambiguous_or_different_speaker(self):
        for later in [
            ("Mina", "Jo says, 'I'll send them.'"),
            ("Mina", "I'll send them if approved."),
            ("Mina", "I can send the notes."),
            ("Jo", "I'll send them."),
        ]:
            doc = meeting(("Mina", "I cannot take it."), later)
            self.assertIn({"code": "cited_withdrawal", "evidence": ["1"]},
                          check(doc, proposal("1", "2"))["cautions"])

    def test_missing_withdrawal_is_pointed_out_without_changing_the_citation(self):
        doc = meeting(("Mina", "I'll send them."), ("Mina", "I withdraw."))
        result = check(doc, proposal("1"))
        self.assertEqual(result["cited"], doc["turns"][:1])
        self.assertEqual(result["cautions"], [
            {"code": "uncited_withdrawal", "evidence": ["2"]}
        ])

    def test_previous_owner_does_not_mask_a_handoff(self):
        doc = meeting(("Jo", "I withdraw."), ("Mina", "I'll send them."))
        self.assertNotIn("cautions", check(doc, proposal("1", "2")))

    def test_pending_does_not_claim_commitment(self):
        answer = dict(proposal("1"), owner=None, decision="pending")
        self.assertNotIn("cautions", check(meeting(("Mina", "I withdraw.")), answer))

    def test_exit_codes_and_bundled_examples(self):
        def cli(*args):
            return subprocess.run(
                [sys.executable, "scripts/owner.py", *args],
                cwd=ROOT, capture_output=True, text=True,
            )

        sample = ("examples/reported.json", "--check", "examples/misassigned.json")
        plain = cli(*sample)
        flag = "--fail-on-caution"
        strict = cli(*sample, flag)
        self.assertEqual((plain.returncode, strict.returncode), (0, 3))
        self.assertEqual(plain.stdout, strict.stdout)
        report = json.loads(strict.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["cautions"], [
            {"code": "reported_speech_possible", "evidence": ["q1"]},
            {"code": "cited_withdrawal", "evidence": ["q2"]},
        ])
        self.assertEqual(cli(sample[0], flag).returncode, 2)
        self.assertEqual(cli(sample[0], "--check", "examples/proposed.json", flag).returncode, 2)
        self.assertEqual(cli("examples/demo.json", "--check", "examples/proposed.json", flag).returncode, 0)


if __name__ == "__main__":
    unittest.main()
