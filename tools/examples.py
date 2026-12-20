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
    saved = example("scope-before-search", "saved")
    public = example("scope-before-search", "public")
    if scope.resolve(query) != saved or dict(query, audience="public", grants=[], scope="public") != public:
        raise ValueError("Unexpected lookup example")
    lookups, reuse = {}, {}
    for audience in ("internal", "public"):
        grants = query["grants"] if audience == "internal" else []
        inputs = [
            dict(query, audience=audience, grants=grants, scope=selected)
            for selected in (query["scope"], "public", None)
        ]
        lookups[audience] = [scope.resolve(current) for current in inputs]
        reuse[audience] = [scope.check(current, saved) for current in inputs]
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
    revised = example("meeting-ownership", "revised")
    if (revised["turns"][:-1] != meeting["turns"][:-1]
            or dict(revised["turns"][-1], text=meeting["turns"][-1]["text"]) != meeting["turns"][-1]):
        raise ValueError("Only the wording of the final turn may change")
    deadlines = deadline_checks(meeting)
    alternate = deadline_checks(revised)
    return dict(
        deadlines=deadlines, revision=dict(turn=revised["turns"][-1], deadlines=alternate),
        lookups=lookups, reuse=reuse, turns=meeting["turns"], states=states, probes=probes,
        caution=dict(draft=draft, result=check),
    )


def deadline_checks(transcript):
    deadlines = []
    for file, warnings in [
        ("stale-due", [{"code": "due_replaced", "evidence": ["m5"]}]),
        ("other-due", [{"code": "due_only_other_speaker", "evidence": ["m2"]}]),
        ("proposed", []),
    ]:
        claim = example("meeting-ownership", file)
        result = owner.check(transcript, claim)
        if not result["ok"] or result.get("cautions", []) != warnings:
            raise ValueError(f"Unexpected deadline check for {file}")
        deadlines.append(dict(draft=claim, result=result))
    return deadlines


if __name__ == "__main__":
    print(json.dumps(snapshots(), ensure_ascii=False, indent=2))
