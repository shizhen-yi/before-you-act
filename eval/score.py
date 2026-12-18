"""Strict field checks on anonymized replies. No model calls or arm labels."""

import json
import sys
from collections import Counter
from pathlib import Path


def distinct(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def score(raw, ref):
    goal = ref["answer"]
    try:
        out = json.loads(raw, object_pairs_hook=distinct)
    except (ValueError, RecursionError):
        out = None
    if not isinstance(out, dict):
        out = {}
    evidence = out.get("evidence")
    candidates = [goal["evidence"]] + ref.get("alternatives", [])
    support = (
        isinstance(evidence, list)
        and all(isinstance(x, str) for x in evidence)
        and len(set(evidence)) == len(evidence)
        and any(set(evidence) == set(g) for g in candidates)
    )
    fields = {k: k in out and out[k] == v for k, v in goal.items() if k != "evidence"}
    checks = dict(fields, evidence=support, schema=set(out) == set(goal))
    return {"pass": all(checks.values()), "checks": checks}


def grade(answers, gold):
    ids = [row["case"] for row in answers]
    assert Counter(ids) == Counter({k: 2 for k in gold})
    assert len({row["tag"] for row in answers}) == len(answers)
    assert all(set(row) == {"case", "tag", "raw"} for row in answers)
    return {row["tag"]: score(row["raw"], gold[row["case"]]) for row in answers}


if __name__ == "__main__":
    data = Path(__file__).resolve().parent / "data"
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else data
    rows = json.loads((root / "masked.json").read_text(encoding="utf-8"))
    keys = json.loads((root / "gold.json").read_text(encoding="utf-8"))
    print(json.dumps(grade(rows, keys), indent=2, sort_keys=True))
