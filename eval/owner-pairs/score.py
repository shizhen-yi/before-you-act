"""Score one owner or null per meeting. Python 3.9+, no network or model."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def unique(record):
    obj = dict(record)
    if len(obj) != len(record):
        raise ValueError("duplicate field in JSON object")
    return obj


def predictions(lines, expected):
    found = {}
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line, object_pairs_hook=unique)
        except (ValueError, RecursionError):
            raise ValueError(f"line {n}: expected one JSON object with unique fields") from None
        if not isinstance(row, dict) or set(row) != {"id", "owner"}:
            raise ValueError(f"line {n}: supply exactly id and owner")
        key, owner = row["id"], row["owner"]
        if not isinstance(key, str) or key not in expected:
            raise ValueError(f"line {n}: unknown case ID")
        if key in found:
            raise ValueError(f"line {n}: duplicate case ID")
        if owner is not None and (not isinstance(owner, str) or not owner.strip()):
            raise ValueError(f"line {n}: use a non-empty name or JSON null")
        found[key] = owner.strip() if owner is not None else None
    missing = expected - found.keys()
    if missing:
        raise ValueError("missing predictions for " + ", ".join(sorted(missing)))
    return found


def score(answers, guessed):
    """Report case IDs only. A pair earns one point when both assignments match."""
    errors = {"assigned_when_open": [], "wrong_person": [], "missed_commitment": []}
    pairs = set()
    failed = set()
    for row in answers:
        key, pair, owner = row["id"], row["pair"], row["owner"]
        pairs.add(pair)
        if guessed[key] == owner:
            continue
        failed.add(pair)
        if owner is None:
            errors["assigned_when_open"].append(key)
        elif guessed[key] is None:
            errors["missed_commitment"].append(key)
        else:
            errors["wrong_person"].append(key)
    return {
        "pairs_correct": len(pairs - failed),
        "pairs": len(pairs),
        "cases_correct": len(answers) - sum(map(len, errors.values())),
        "cases": len(answers),
        "errors": {kind: sorted(ids) for kind, ids in errors.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="write all-null answers as JSONL")
    mode.add_argument("--predictions", type=Path, help="score a JSONL file")
    mode.add_argument("--baseline", choices=["first", "last", "empty"], help="score a simple rule")
    args = parser.parse_args()
    try:
        inputs = (ROOT / "cases.jsonl").read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line, object_pairs_hook=unique) for line in inputs]
        if args.template:
            for row in rows:
                print(json.dumps({"id": row["id"], "owner": None}))
            return 0
        key = json.loads((ROOT / "answers.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
        ids = {row["id"] for row in rows}
        if ids != {row["id"] for row in key} or len(ids) != len(rows) or len(ids) != len(key):
            raise ValueError("case IDs and answer key do not agree")
        if args.predictions:
            with args.predictions.open(encoding="utf-8") as src:
                guesses = predictions(src, ids)
        else:
            index = 0 if args.baseline == "first" else -1
            guesses = {
                r["id"]: None if args.baseline == "empty" else r["turns"][index]["speaker"]
                for r in rows
            }
        result = score(key, guesses)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["pairs_correct"] == result["pairs"] else 1


if __name__ == "__main__":
    sys.exit(main())
