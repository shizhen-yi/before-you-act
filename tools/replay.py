"""Verify frozen files, reconstruct prompts and re-score saved replies offline."""

import hashlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "eval" / "data"
sys.path.insert(0, str(ROOT / "eval"))
import prompts
from prompts import help_case, prompt
from score import grade


def load(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    archive = ROOT / "eval" / "meeting-ownership-1.0.0.zip"
    expected = "fa43a9f5b016977d03099659d25164604cc2e90ced50cb8cfe769f96ff299a0b"
    assert sha(archive.read_bytes()) == expected, archive
    # Both studies ran with v1.0.0. Recreate only their pinned skill files.
    prefix = "skills/meeting-ownership/"
    with tempfile.TemporaryDirectory() as tmp, ZipFile(archive) as original:
        root = Path(tmp).resolve()
        for file, digest in load("freeze").items():
            if file.startswith(prefix):
                data = original.read(file[len(prefix):])
            else:
                data = (ROOT / file).read_bytes()
            assert sha(data) == digest, file
            if file.startswith("skills/"):
                target = (root / file).resolve()
                assert target.is_relative_to(root / "skills"), file
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        with patch.object(prompts, "SKILLS", root / "skills"):
            return verify_study()


def verify_study():
    questions, answers = load("questions"), load("masked")
    grades = grade(answers, load("gold"))
    assert grades == load("grades"), "Grades changed"
    key = load("key")
    assert set(grades) == set(key)
    paired = {k: {} for k in questions}
    with tempfile.TemporaryDirectory() as tmp:
        for row in answers:
            tag, case = row["tag"], row["case"]
            arm = key[tag]["arm"]
            assert arm in ("plain", "assisted") and arm not in paired[case]
            record = questions[case]
            helper = (
                help_case(record, Path(tmp, "case.json")) if arm == "assisted" else None
            )
            text = prompt(record, arm, helper)
            assert sha(text.encode()) == key[tag]["prompt"], (case, arm)
            paired[case][arm] = grades[tag]

    summary = {}
    for prefix in ("K", "M", ""):
        rows = [v for k, v in paired.items() if k.startswith(prefix)]
        result = {"cases": len(rows)}
        for arm in ("plain", "assisted"):
            result[arm] = {
                "pass": sum(x[arm]["pass"] for x in rows),
                "decision": sum(x[arm]["checks"]["decision"] for x in rows),
            }
        for a, b, label in [
            (1, 1, "both"),
            (1, 0, "plain_only"),
            (0, 1, "assisted_only"),
            (0, 0, "neither"),
        ]:
            result[label] = sum(
                x["plain"]["pass"] == a and x["assisted"]["pass"] == b for x in rows
            )
        summary[prefix or "all"] = result
    return summary


if __name__ == "__main__":
    for name in ("data", "retest"):
        DATA = ROOT / "eval" / name
        print("Original" if name == "data" else "Replication")
        summary = verify()
        assert summary == load("summary")
        for case, line in summary.items():
            print(
                f"{case:3}  plain {line['plain']['pass']:2}  assisted {line['assisted']['pass']:2}  out of {line['cases']:2}"
            )
        print("Verified frozen files, 48 user prompts and 48 scores.")
