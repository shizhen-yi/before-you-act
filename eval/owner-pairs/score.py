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


def evaluate(rows, key, path, rule):
    if path is not None:
        with path.open(encoding="utf-8") as src:
            guesses = predictions(src, {r["id"] for r in rows})
    else:
        index = 0 if rule == "first" else -1
        guesses = {
            r["id"]: None if rule == "empty" else r["turns"][index]["speaker"]
            for r in rows
        }
    return score(key, guesses)


def compare(key, before, after):
    """Compare exact decisions by ID, even when both versions fail a pair."""
    groups = {r["id"]: r["pair"] for r in key}

    def misses(report):
        cases = {item for ids in report["errors"].values() for item in ids}
        return cases, {groups[item] for item in cases}

    old_cases, old_pairs = misses(before)
    new_cases, new_pairs = misses(after)
    return {
        "before": before,
        "after": after,
        "regressed_cases": sorted(new_cases - old_cases),
        "recovered_cases": sorted(old_cases - new_cases),
        "regressed_pairs": sorted(new_pairs - old_pairs),
        "recovered_pairs": sorted(old_pairs - new_pairs),
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit 1 for any error in a single score, or any newly wrong case in "
               "a comparison. Invalid input exits 2.",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="write all-null answers as JSONL")
    mode.add_argument("--predictions", type=Path, help="score a JSONL file")
    rules = ["first", "last", "empty"]
    mode.add_argument("--baseline", choices=rules, help="score a simple rule")
    prior = parser.add_mutually_exclusive_group()
    prior.add_argument("--against", type=Path, help="compare with a previous JSONL file")
    prior.add_argument("--against-baseline", choices=rules, help="compare with a previous rule")
    args = parser.parse_args()
    comparing = args.against is not None or args.against_baseline is not None
    if comparing and args.template:
        parser.error("--template cannot be used for comparison")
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
        result = evaluate(rows, key, args.predictions, args.baseline)
        if comparing:
            previous = evaluate(rows, key, args.against, args.against_baseline)
            result = compare(key, previous, result)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    if comparing:
        return 1 if result["regressed_cases"] else 0
    return 0 if result["pairs_correct"] == result["pairs"] else 1


if __name__ == "__main__":
    sys.exit(main())
