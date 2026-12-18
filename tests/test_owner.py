import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1] / "skills" / "meeting-ownership"
SCRIPT = ROOT / "scripts" / "owner.py"


class OwnerTests(unittest.TestCase):
    def run_inspect(self, data):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "in.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            return json.loads(
                subprocess.check_output([sys.executable, SCRIPT, p], text=True)
            )

    def test_preserves_proposal_and_acceptance_signals(self):
        data = {
            "type": "M",
            "task": "refresh deck",
            "turns": [
                {"id": "a", "speaker": "Mina", "text": "Jo could take the refresh."},
                {"id": "b", "speaker": "Jo", "text": "I will refresh the deck Friday."},
            ],
        }
        out = self.run_inspect(data)
        self.assertTrue(out["turns"][0]["proposal_signal"])
        self.assertTrue(out["turns"][1]["acceptance_signal"])
        self.assertEqual(out["turns"][1]["due_phrase"], "Friday")

    def test_check_requires_copied_owner_and_due(self):
        data = {
            "type": "M",
            "task": "send the brief",
            "turns": [
                {"id": "a", "speaker": "Nia", "text": "I will send the brief tomorrow."}
            ],
        }
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            source = d / "in.json"
            answer = d / "answer.json"
            source.write_text(json.dumps(data), encoding="utf-8")
            answer.write_text(
                json.dumps(
                    {
                        "decision": "committed",
                        "owner": "Nia",
                        "due": "tomorrow",
                        "evidence": ["a"],
                    }
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, SCRIPT, source, "--check", answer],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0)
            self.assertIn('"ok": true', result.stdout)

    def test_bad_due_and_unknown_id_fail_without_traceback(self):
        data = {
            "type": "M",
            "task": "send brief",
            "turns": [{"id": "a", "speaker": "Nia", "text": "I will send brief."}],
        }
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            source = d / "in.json"
            answer = d / "a.json"
            source.write_text(json.dumps(data), encoding="utf-8")
            answer.write_text(
                json.dumps(
                    {
                        "decision": "committed",
                        "owner": "Nia",
                        "due": "Friday",
                        "evidence": ["missing"],
                    }
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, SCRIPT, source, "--check", answer],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_demo_runs(self):
        result = subprocess.check_output(
            [sys.executable, SCRIPT, ROOT / "examples/demo.json"], text=True
        )
        self.assertIn("withdrawal_signal", result)


if __name__ == "__main__":
    unittest.main()
