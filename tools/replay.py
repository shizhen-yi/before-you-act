"""Verify frozen files, reconstruct prompts and re-score saved replies offline."""

import hashlib
import json
import sys
import tempfile
from contextlib import contextmanager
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


@contextmanager
def frozen_skills():
    """Pin both replay and payload diagnostics to the original prompts."""
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    # Rebuild each study with the two releases used to generate its prompts.
    archives = {
        "meeting-ownership": "fa43a9f5b016977d03099659d25164604cc2e90ced50cb8cfe769f96ff299a0b",
        "scope-before-search": "e87c2efbd57748ec4dfe7e70f528e913d67476524c73b1b21eef4258f8624a6e",
    }
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        frozen = load("freeze")
        for name, expected in archives.items():
            archive = ROOT / "eval" / (name + "-1.0.0.zip")
            assert sha(archive.read_bytes()) == expected, archive
            prefix = "skills/" + name + "/"
            with ZipFile(archive) as original:
                for file, digest in frozen.items():
                    if not file.startswith(prefix):
                        continue
                    data = original.read(file[len(prefix):])
                    assert sha(data) == digest, file
                    target = (root / file).resolve()
                    assert target.is_relative_to(root / "skills" / name), file
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
        for file, digest in frozen.items():
            directory = root if file.startswith("skills/") else ROOT
            assert sha((directory / file).read_bytes()) == digest, file
        with patch.object(prompts, "SKILLS", root / "skills"):
            yield


def verify():
    with frozen_skills():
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
