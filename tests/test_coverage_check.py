import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "eval" / "owner-pairs"
sys.path.insert(0, str(ROOT))
import coverage_check as review


def call(*args):
    return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "coverage_check.py"), *args],
                          capture_output=True, text=True, timeout=10)


class CoverageTests(unittest.TestCase):
    def test_destination_fixed_as_owner_coverage_changes(self):
        expected = {"complete": "supported", "answer_gap": "answer_gap",
                    "proof_gap": "proof_gap", "wrong_owner": "contradicted",
                    "proof_extra": "proof_extra"}
        rows = {key: review.example(key) for key in expected}
        self.assertEqual(set(expected), set(review.CASES))
        self.assertEqual(len({r["context"] for r in rows.values()}), 1)
        self.assertEqual(len({r["question"] for r in rows.values()}), 1)
        self.assertEqual(rows["complete"]["answer"], rows["proof_gap"]["answer"])
        self.assertEqual(rows["answer_gap"]["answer"], rows["proof_extra"]["answer"])
        self.assertEqual(rows["answer_gap"]["claims"], rows["proof_gap"]["claims"])
        self.assertEqual(rows["complete"]["claims"], rows["proof_extra"]["claims"])
        key = json.loads((ROOT / "answers.json").read_text(encoding="utf-8"))
        self.assertEqual(next(x["owner"] for x in key if x["id"] == "m01"), "Riley")
        for name, label in expected.items():
            row = rows[name]
            for claim in row["claims"]:
                self.assertIn(claim["evidence_quote"], row["context"])
            self.assertEqual(review.check(row), dict(
                points=["supported", label], unmapped_claims=[]))

    def test_claim_order_is_explicit(self):
        row = review.example("complete")
        row["claims"].reverse()
        self.assertEqual(review.check(row)["points"], ["wording_review"] * 2)
        row["points"]["destination"]["claim"] = 2
        row["points"]["owner"]["claim"] = 1
        row["claims"][0]["verdict"] = "UNGROUNDED"
        self.assertEqual(review.check(row)["points"], ["supported", "ungrounded"])

    def test_unmapped_claims_are_visible(self):
        row = review.example("complete")
        del row["points"]["owner"]
        self.assertEqual(review.check(row)["unmapped_claims"], [2])

    def test_reject_incomplete_or_ambiguous_mapping(self):
        for item in ({}, {"excerpt": None}, {"excerpt": "never said", "claim": 2},
                     *({"excerpt": None, "claim": n} for n in (0, 1, 3, True, "2", -1))):
            row = review.example("complete")
            row["points"]["owner"] = item
            with self.assertRaises(ValueError):
                review.check(row)
        row = review.example("answer_gap")
        row["claims"][0]["verdict"] = "MAYBE"
        with self.assertRaises(ValueError):
            review.check(row)

    def test_round_trip_and_no_text_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private-name.json"
            source = call("--case", "proof_gap")
            self.assertEqual(source.returncode, 0)
            path.write_text(source.stdout, encoding="utf-8")
            result = call("--check", str(path))
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout), dict(
                points=["supported", "proof_gap"], unmapped_claims=[]))
            for raw in (b'{"private":1,"private":2}', b'\xff', b'x' * 1048577):
                path.write_bytes(raw)
                result = call("--check", str(path))
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)
                self.assertNotIn("private", result.stderr)

    def test_empty_answer_is_explicit(self):
        self.assertEqual(review.check(dict(answer="", claims=[], points={
            "owner": {"excerpt": None, "claim": None}}))["points"], ["answer_gap"])


if __name__ == "__main__":
    unittest.main()
