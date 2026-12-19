"""Print the fictional snapshots used in the interactive examples as JSON."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills"
for name in ("scope-before-search", "meeting-ownership"):
    sys.path.insert(0, str(ROOT / name / "scripts"))
import scope
import owner


def example(skill, file="demo"):
    path = ROOT / skill / "examples" / (file + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def snapshots():
    query = example("scope-before-search")
    lookups = {}
    for audience in ("internal", "public"):
        grants = query["grants"] if audience == "internal" else []
        lookups[audience] = [
            scope.resolve(dict(query, audience=audience, grants=grants, scope=selected))
            for selected in (query["scope"], "public", None)
        ]
    meeting = example("meeting-ownership")
    # Editorial readings by step. The checker verifies citation structure only.
    stages = [
        ("pending", None, None, ["m1"]),
        ("committed", "Jo", "Thursday", ["m2"]),
        ("pending", None, None, ["m2", "m3"]),
        ("committed", "Mina", "Friday", ["m4"]),
        ("committed", "Mina", "Monday", ["m4", "m5"]),
    ]
    states = []
    for i, (decision, speaker, due, evidence) in enumerate(stages, 1):
        current = dict(meeting, turns=meeting["turns"][:i])
        proposal = dict(decision=decision, owner=speaker, due=due, evidence=evidence)
        if not owner.check(current, proposal)["ok"]:
            raise ValueError(proposal)
        states.append(proposal)
    if states[-1] != example("meeting-ownership", "proposed"):
        raise ValueError("Unexpected final state")
    # A nomination contains Mina's name as speaker and a real day.
    # Compare three proposals about line 1 against the structural checker.
    probes = []
    for who, day in [("Jo", "Thursday"), ("Mina", "Tuesday"), ("Mina", "Thursday")]:
        claim = dict(decision="committed", owner=who, due=day, evidence=["m1"])
        result = owner.check(dict(meeting, turns=meeting["turns"][:1]), claim)
        probes.append(dict(owner=who, day=day, ok=result["ok"]))
    if [x["ok"] for x in probes] != [False, False, True]:
        raise ValueError("Unexpected checker results")
    report = example("meeting-ownership", "reported")
    draft = example("meeting-ownership", "misassigned")
    check = owner.check(report, draft)
    expected = [
        {"code": "reported_speech_possible", "evidence": ["q1"]},
        {"code": "cited_withdrawal", "evidence": ["q2"]},
    ]
    if not check["ok"] or check.get("cautions") != expected:
        raise ValueError("Unexpected wording cautions")
    return dict(
        lookups=lookups, turns=meeting["turns"], states=states, probes=probes,
        caution=dict(draft=draft, result=check),
    )


if __name__ == "__main__":
    print(json.dumps(snapshots(), ensure_ascii=False, indent=2))
