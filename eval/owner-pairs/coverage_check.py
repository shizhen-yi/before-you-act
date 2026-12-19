#!/usr/bin/env python3
"""Compare annotated answer excerpts with recorded judge claims. No model calls."""
import argparse
import json
from pathlib import Path
import sys


CASES = ("complete", "answer_gap", "proof_gap", "wrong_owner", "proof_extra")
VERDICTS = ("SUPPORTED", "CONTRADICTED", "UNGROUNDED")


def require(test):
    if not test:
        raise ValueError("Invalid coverage annotation")


def string(text):
    return isinstance(text, str) and bool(text.strip())


def check(row):
    """A human supplies both alignments. Null explicitly marks an absence."""
    require(isinstance(row, dict))
    answer, claims, points = row.get("answer"), row.get("claims"), row.get("points")
    require(isinstance(answer, str) and isinstance(claims, list))
    require(isinstance(points, dict) and points)
    for claim in claims:
        require(isinstance(claim, dict) and string(claim.get("claim")))
        require(claim.get("verdict") in VERDICTS)
    used, checks = set(), []
    for name, point in points.items():
        require(string(name) and isinstance(point, dict) and set(point) == {"excerpt", "claim"})
        text, number = point["excerpt"], point["claim"]
        require(text is None or (string(text) and text in answer))
        state = "answer_gap" if text is None else "proof_gap"
        if number is not None:
            require(type(number) is int and 1 <= number <= len(claims) and number not in used)
            used.add(number)
            claim = claims[number - 1]
            if text is None:
                state = "proof_extra"
            elif text != claim["claim"]:
                state = "wording_review"
            else:
                state = claim["verdict"].lower()
        checks.append(state)
    return {"points": checks,
            "unmapped_claims": [n for n in range(1, len(claims) + 1) if n not in used]}


def example(case):
    """A two-point question and five hand-authored answer/proof combinations."""
    require(case in CASES)
    path = Path(__file__).with_name("cases.jsonl")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    meeting, = [r for r in rows if r["id"] == "m01"]
    source = "\n".join(t["speaker"] + ": " + t["text"] for t in meeting["turns"])
    channel = "It goes to the release channel."
    owner = "Jordan will post it." if case == "wrong_owner" else "Riley will post it."
    answered = case not in ("answer_gap", "proof_extra")
    judged = case not in ("answer_gap", "proof_gap")
    claims = [dict(claim=channel, verdict="SUPPORTED",
                   evidence_quote="post it to the release channel", reasoning="Destination named")]
    if judged:
        verdict = "CONTRADICTED" if case == "wrong_owner" else "SUPPORTED"
        claims.append(dict(claim=owner, verdict=verdict,
                           evidence_quote="Riley, I’m handing it over to you now.",
                           reasoning="Jordan hands the task to Riley"))
    points = {"destination": dict(excerpt=channel, claim=1),
              "owner": dict(excerpt=owner if answered else None, claim=2 if judged else None)}
    return {"question": "Where should the accessibility report go, and who will post it after the handoff?",
            "context": source, "answer": channel + (" " + owner if answered else ""),
            "claims": claims, "points": points}


def unique(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result)
        result[name] = value
    return result


def invalid(_):
    raise ValueError("Invalid JSON constant")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--case", choices=CASES, help="Print one public annotated example as JSON")
    group.add_argument("--check", type=Path, help="Read one annotated JSON object up to 1 MiB")
    args = parser.parse_args()
    try:
        if args.case:
            print(json.dumps(example(args.case), indent=2))
        elif args.check:
            require(args.check.is_file())
            with args.check.open("rb") as handle:
                data = handle.read(1048577)
            require(len(data) <= 1048576)
            row = json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
            print(json.dumps(check(row)))
        else:
            print("case          destination   owner")
            for case in CASES:
                destination, owner = check(example(case))["points"]
                print(f"{case:13} {destination:13} {owner}")
    except (OSError, ValueError, RecursionError):
        print("Check the JSON file, excerpts and one-based claim positions.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
