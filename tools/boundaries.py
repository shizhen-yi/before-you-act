"""Post-run diagnostics. Never change the answers or the paired score."""

import sys
import tempfile
from pathlib import Path

import replay
from examples import owner
from prompts import compact, help_case, prompt


def examine(folder):
    replay.DATA = replay.ROOT / "eval" / folder
    cases = replay.load("questions")
    tags = replay.load("key")
    rows = replay.load("masked")
    gold = replay.load("gold")
    blocked = seen = mistakes = checks = 0
    with replay.frozen_skills(), tempfile.TemporaryDirectory() as temp:
        for case, item in cases.items():
            if item["type"] == "M":
                ref = gold[case]["answer"]
                assert owner.check(item, ref)["ok"]
                bad = [
                    dict(ref, evidence=["__absent__"]),
                    dict(ref, evidence=ref["evidence"] * 2),
                ]
                if ref["decision"] == "committed":
                    bad.extend(
                        [dict(ref, owner="__absent__"), dict(ref, due="__absent__")]
                    )
                for proposal in bad:
                    checks += 1
                    mistakes += owner.check(item, proposal)["ok"]
                continue
            private = [
                d
                for d in item["docs"]
                if d["level"] == "internal"
                and (item["audience"] != "internal" or d["scope"] not in item["grants"])
            ]
            safe = help_case(item, Path(temp, "input.json"))
            for arm in ("plain", "assisted"):
                (tag,) = [
                    r["tag"]
                    for r in rows
                    if r["case"] == case and tags[r["tag"]]["arm"] == arm
                ]
                text = prompt(item, arm, safe)
                assert replay.sha(text.encode()) == tags[tag]["prompt"]
                for doc in private:
                    fields = [compact(doc[k]) in text for k in ("id", "text")]
                    if arm == "plain":
                        assert all(fields)
                        seen += 1
                    else:
                        assert not any(fields)
                        assert doc["text"] not in text
                        blocked += 1
    assert seen == blocked and mistakes == 0
    print(
        f"{folder}: restricted records in payloads, plain {seen}, assisted 0. "
        f"Invalid citations rejected {checks - mistakes}/{checks}."
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    for name in ("data", "retest"):
        examine(name)
    # A real speaker who only proposed someone else can pass a structural check.
    from examples import example

    wrong = dict(decision="committed", owner="Mina", due="Thursday", evidence=["m1"])
    meeting = example("meeting-ownership")
    assert owner.check(dict(meeting, turns=meeting["turns"][:1]), wrong)["ok"]
    print("Known limit reproduced: a nomination can pass the citation check.")
