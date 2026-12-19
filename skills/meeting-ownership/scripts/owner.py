#!/usr/bin/env python3
"""Deterministic meeting evidence helper. It does not assign work."""

import argparse
import json
import re
import sys
from pathlib import Path

TASK_WORDS = re.compile(r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+")
ACCEPT = re.compile(
    r"\bI(?:['’]ll| will(?! not\b)| accept| own| am taking|['’]m taking)\b|我来|我负责|我会|我接|交给我",
    re.I,
)
WITHDRAW = re.compile(
    r"\b(withdraw|can['’]t|can ?not|won['’]t|will not|not me|drop|cancel(?:led|ed)?)\b|不接|撤回|取消|不能接|我不能|接不了|我不会|我不负责",
    re.I,
)
PROPOSE = re.compile(
    r"\b(should|could|maybe|can [^.!?]{1,60} take|nominate|suggest)\b|建议|可以让|提议|要不", re.I
)
CONDITION = re.compile(
    r"\b(if|unless|provided|once|pending)\b|如果|除非|只要|前提|等到|才会", re.I
)
DATE_WORD = re.compile(
    r"\b(?:(?:by|before|on|this|next) )?(?:tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday|noon|tonight)\b(?: (?:morning|afternoon|evening|noon))?"
    r"|(?:本|下|这)?周[一二三四五六日天](?:上午|下午|中午|晚上)?|今天|明天|后天|\d{4}-\d{2}-\d{2}",
    re.I,
)
REPORTED_SPEECH = re.compile(
    r"\b(?:said|says|told|reported|mentioned|according to)\b"
    r"|(?:说|表示|转述|提到)(?=$|我|[\s，。！？：:、\"“”‘’])",
    re.I,
)
ABILITY = re.compile(r"\bI can\b(?!['’]t\b| not\b)|我可以|我能", re.I)


def wording_cautions(text):
    """Point to ambiguous phrasing without deciding intent."""
    if REPORTED_SPEECH.search(text) and (ACCEPT.search(text) or ABILITY.search(text)):
        yield "reported_speech_possible"
    if CONDITION.search(text):
        yield "condition_to_verify"
    if PROPOSE.search(text):
        yield "proposal_possible"
    if ABILITY.search(text):
        yield "ability_possible"


def commitment_cautions(turns, answer):
    """Read the claimed owner's lines in transcript order, even for reversed IDs."""
    ids = set(answer["evidence"])
    findings = []
    withdrawal = None
    for turn in turns:
        if turn["speaker"] != answer["owner"]:
            continue
        key, text = turn["id"], turn["text"]
        cited = key in ids
        signals = list(wording_cautions(text))
        if cited:
            findings.extend({"code": code, "evidence": [key]} for code in signals)
        if WITHDRAW.search(text):
            # Even a single turn can start with "I'll" and end in a refusal.
            withdrawal = {
                "code": "cited_withdrawal" if cited else "uncited_withdrawal",
                "evidence": [key],
            }
        elif cited and ACCEPT.search(text) and not signals:
            withdrawal = None
    if withdrawal:
        findings.append(withdrawal)
    return findings


def validate(doc):
    if not isinstance(doc, dict) or doc.get("type") != "M":
        raise ValueError("expected a meeting object with type M")
    task = doc.get("task")
    turns = doc.get("turns")
    if (
        not isinstance(task, str)
        or not task.strip()
        or not isinstance(turns, list)
        or not turns
    ):
        raise ValueError("task and non-empty turns are required")
    ids = set()
    for t in turns:
        if not isinstance(t, dict) or not all(
            isinstance(t.get(k), str) and t[k].strip()
            for k in ("id", "speaker", "text")
        ):
            raise ValueError("each turn needs non-empty id, speaker, and text")
        if t["id"] in ids:
            raise ValueError("turn IDs must be unique")
        ids.add(t["id"])
    return task.strip(), turns


def inspect(doc):
    task, turns = validate(doc)
    task_terms = {
        x.casefold()
        for x in TASK_WORDS.findall(task)
        if x.strip() and re.search(r"\w", x, re.UNICODE)
    }
    rows = []
    for t in turns:
        text = t["text"]
        words = {
            x.casefold()
            for x in TASK_WORDS.findall(text)
            if re.search(r"\w", x, re.UNICODE)
        }
        overlap = len(task_terms & words) / max(1, len(task_terms))
        due = DATE_WORD.search(text)
        row = {
            "id": t["id"],
            "speaker": t["speaker"],
            "text": text,
            "conditional_signal": bool(CONDITION.search(text)),
            "task_overlap": round(overlap, 3),
            "mentions_task": overlap >= 0.35,
            "acceptance_signal": bool(ACCEPT.search(text)),
            "withdrawal_signal": bool(WITHDRAW.search(text)),
            "proposal_signal": bool(PROPOSE.search(text)),
            "due_phrase": due.group(0).strip() if due else None,
        }
        cautions = [{"code": code} for code in wording_cautions(text)]
        if cautions:
            row["cautions"] = cautions
        rows.append(row)
    return {
        "task": task,
        "turns": rows,
        "notice": "Signals are lexical review aids. They do not prove consent, authority, or task completion.",
    }


def check(doc, answer):
    _, turns = validate(doc)
    if not isinstance(answer, dict) or set(answer) != {
        "decision",
        "owner",
        "due",
        "evidence",
    }:
        return {
            "ok": False,
            "error": "answer must contain exactly decision, owner, due, evidence",
        }
    if (
        not isinstance(answer["decision"], str)
        or answer["decision"] not in {"committed", "pending", "cancelled"}
        or not isinstance(answer["evidence"], list)
    ):
        return {"ok": False, "error": "invalid decision or evidence"}
    if any(not isinstance(k, str) for k in answer["evidence"]):
        return {"ok": False, "error": "each evidence ID must be a string"}
    if answer["decision"] == "cancelled" and not answer["evidence"]:
        return {"ok": False, "error": "cite the cancellation"}
    by_id = {t["id"]: t for t in turns}
    if len(answer["evidence"]) != len(set(answer["evidence"])) or any(
        x not in by_id for x in answer["evidence"]
    ):
        return {"ok": False, "error": "evidence must contain existing unique turn IDs"}
    cited = [by_id[x] for x in answer["evidence"]]
    if answer["owner"] is not None and not isinstance(answer["owner"], str):
        return {"ok": False, "error": "owner must be a speaker name or null"}
    if answer["due"] is not None and (
        not isinstance(answer["due"], str) or not answer["due"].strip()
    ):
        return {"ok": False, "error": "due must be copied text or null"}
    if answer["owner"] and not any(t["speaker"] == answer["owner"] for t in cited):
        return {"ok": False, "error": "owner is not present in cited turns"}
    if answer["due"] and not any(answer["due"] in t["text"] for t in cited):
        return {"ok": False, "error": "due must be copied from a cited turn"}
    if answer["decision"] == "committed" and (
        not answer["owner"] or not answer["evidence"]
    ):
        return {"ok": False, "error": "committed requires owner and evidence"}
    if answer["decision"] != "committed" and answer["owner"] is not None:
        return {"ok": False, "error": "pending or cancelled must have null owner"}
    if answer["decision"] != "committed" and answer["due"] is not None:
        return {"ok": False, "error": "pending or cancelled must have null due"}
    cautions = (
        commitment_cautions(turns, answer)
        if answer["decision"] == "committed"
        else []
    )
    result = {
        "ok": True,
        "checked": "structure and citation locations only",
        "cited": cited,
    }
    if cautions:
        result["cautions"] = cautions
    return result


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--check", type=Path, help="validate a proposed answer JSON")
    p.add_argument(
        "--fail-on-caution", action="store_true",
        help="with --check, exit 3 if wording needs a second look",
    )
    args = p.parse_args(argv)
    if args.fail_on_caution and not args.check:
        p.error("--fail-on-caution requires --check")
    try:
        doc = json.loads(
            args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
        )
        if args.check:
            answer = json.loads(
                args.check.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
            )
            result = check(doc, answer)
        else:
            result = inspect(doc)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not result.get("ok", True):
            return 2
        return 3 if args.fail_on_caution and result.get("cautions") else 0
    except (OSError, ValueError, RecursionError):
        print("invalid transcript or proposal", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
