"""Local contract tests for the fictional meeting pairs, separate from the studies."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "eval" / "owner-pairs"
ROWS = [json.loads(line) for line in (ROOT / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
KEY = json.loads((ROOT / "answers.json").read_text(encoding="utf-8"))


def call(*args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(ROOT / "score.py"), *args],
        capture_output=True, text=True, encoding="utf-8", timeout=10,
    )


def predict(lines):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "my predictions.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return call("--predictions", path)


def lines(rows):
    return [json.dumps({"id": r["id"], "owner": r["owner"]}, ensure_ascii=False) for r in rows]


class OwnerPairs(unittest.TestCase):
    def test_exactly_one_utterance_changes(self):
        cases = {r["id"]: r for r in ROWS}
        self.assertEqual(len(cases), 16)
        self.assertEqual({r["id"] for r in KEY}, set(cases))
        self.assertEqual(len(KEY), len(ROWS))
        for row in ROWS:
            self.assertEqual(set(row), {"id", "task", "turns"})
            for turn in row["turns"]:
                self.assertEqual(set(turn), {"id", "speaker", "text"})
        pairs = {}
        for answer in KEY:
            case = cases[answer["id"]]
            if answer["owner"] is not None:
                self.assertIn(answer["owner"], {t["speaker"] for t in case["turns"]})
            self.assertTrue(answer["reason"].strip())
            pairs.setdefault(answer["pair"], []).append(case)
        self.assertEqual(len(pairs), 8)
        for a, b in pairs.values():
            self.assertEqual(a["task"], b["task"])
            self.assertEqual(len(a["turns"]), len(b["turns"]))
            changed = 0
            for x, y in zip(a["turns"], b["turns"]):
                self.assertEqual((x["id"], x["speaker"]), (y["id"], y["speaker"]))
                changed += x["text"] != y["text"]
            self.assertEqual(changed, 1)

    def test_all_and_one_miss(self):
        result = predict(lines(reversed(KEY)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["pairs_correct"], 8)
        answer = [dict(row) for row in KEY]
        r = next(row for row in answer if row["owner"] is None)
        r["owner"] = "Unknown person"
        result = predict(lines(answer))
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual((report["cases_correct"], report["pairs_correct"]), (15, 7))
        self.assertEqual(report["errors"]["assigned_when_open"], [r["id"]])

    def test_baselines_and_template(self):
        for name, count in (("first", 5), ("last", 5), ("empty", 6)):
            result = call("--baseline", name)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual(report["pairs_correct"], 1)
            self.assertEqual(report["cases_correct"], count)
        self.assertEqual(len(report["errors"]["missed_commitment"]), 10)
        template = call("--template")
        self.assertEqual(template.returncode, 0)
        self.assertEqual(predict(template.stdout.splitlines()).stdout, result.stdout)

    def test_blank_lines_and_padded_names(self):
        padded = [dict(row, owner=" " + row["owner"] + "  ") if row["owner"] else row for row in KEY]
        result = predict([" "] + lines(padded) + [""])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["pairs_correct"], 8)

    def test_invalid_input_fails_before_scoring(self):
        valid = lines(KEY)
        invalid = [
            valid[:-1], valid + valid[:1], ["{}"], ["[]"], ["{"],
            ['{"id":"m01","owner":false}'], ['{"id":"m01","owner":" "}'],
            ['{"id":"m01","owner":null,"owner":null}'],
            ['{"id":"m01","owner":null,"reason":"copied"}'],
            ['{"id":"m17","owner":null}'], ['{"id":[],"owner":null}'],
        ]
        for batch in invalid:
            with self.subTest(prefix=batch[0]):
                result = predict(batch)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_equal_totals_can_hide_new_errors(self):
        result = call("--baseline", "last", "--against-baseline", "first")
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        for side, rule in (("before", "first"), ("after", "last")):
            self.assertEqual(report[side], json.loads(call("--baseline", rule).stdout))
        self.assertEqual(report["regressed_cases"], ["m04", "m05"])
        self.assertEqual(report["recovered_cases"], ["m09", "m12"])
        self.assertEqual(report["regressed_pairs"], [])
        self.assertEqual(report["recovered_pairs"], [])

    def test_compare_by_id_and_keep_names_out_of_reports(self):
        # Lose one complete pair and also miss a case in an already failing pair.
        def write(path, wrong, rows):
            batch = [dict(row, owner="Other speaker") if row["id"] in wrong else row for row in rows]
            path.write_text("\n".join(lines(batch)), encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp) / "before.jsonl", Path(tmp) / "after.jsonl"
            write(old, {"m08"}, KEY)
            write(new, {"m08", "m15", "m03"}, reversed(KEY))
            newer = call("--predictions", new, "--against", old)
            self.assertEqual(newer.returncode, 1)
            self.assertNotIn("Other speaker", newer.stdout + newer.stderr)
            report = json.loads(newer.stdout)
            self.assertEqual(report["regressed_cases"], ["m03", "m15"])
            self.assertEqual(report["regressed_pairs"], ["en2"])
            older = call("--predictions", old, "--against", new)
            self.assertEqual(older.returncode, 0)
            recovery = json.loads(older.stdout)
            self.assertEqual(recovery["recovered_cases"], ["m03", "m15"])
            self.assertEqual(recovery["recovered_pairs"], ["en2"])
            self.assertEqual(recovery["after"]["cases_correct"], 15)

    def test_mixed_modes_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.jsonl"
            path.write_text(call("--template").stdout, encoding="utf-8")
            left = call("--predictions", path, "--against-baseline", "empty")
            right = call("--baseline", "empty", "--against", path)
            self.assertEqual((left.returncode, right.returncode), (0, 0))
            self.assertEqual(left.stdout, right.stdout)
            path.write_text('{"id":"m03","owner":"Private name"}', encoding="utf-8")
            for args in (
                ("--baseline", "last", "--against", path),
                ("--predictions", path, "--against-baseline", "first"),
                ("--template", "--against", path),
                ("--template", "--against-baseline", "empty"),
                ("--baseline", "first", "--against", path, "--against-baseline", "last"),
            ):
                with self.subTest(args=args):
                    result = call(*args)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Private name", result.stderr)


if __name__ == "__main__":
    unittest.main()
