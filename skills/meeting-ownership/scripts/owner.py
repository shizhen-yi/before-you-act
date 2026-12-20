#!/usr/bin/env python3
"""Deterministic meeting evidence helper. It does not assign work."""

import argparse
import json
import re
import sys
from pathlib import Path

TASK_WORDS = re.compile(r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+")
# Match the local phrase, so a "never" in a different clause cannot
# suppress a first-person commitment. Share the rule with the timeline check.
MODIFIERS = r"(?:(?:absolutely|certainly|definitely|really|simply|probably|still|personally|just|most)\s+){0,2}"
NEGATIVE = (
    rf"\s+{MODIFIERS}(?:not(?!\s+(?:only|just|merely)\b)|never|no\s+longer)\b"
)
ACCEPT = re.compile(
    rf"\bI(?:['’]ll|\s+will)\b(?!{NEGATIVE})"
    r"|\bI(?: accept| own| am taking|['’]m taking)\b"
    r"|我来(?!不了|不及)|我负责|我会(?!不)|我接(?!不了)|交给我",
    re.I,
)
WITHDRAW = re.compile(
    rf"(?:\bwill|\bI['’]ll){NEGATIVE}"
    r"|\b(withdraw|can['’]t|can ?not|won['’]t|not me|drop|cancel(?:led|ed)?)\b"
    r"|\bI(?:\s+refuse|\s+decline|\s+retract)\b"
    r"|\bI(?:\s+am|['’]m)\s+(?:not|never)\s+(?:going\s+to|taking|doing|accepting)\b"
    r"|\bI\s+(?:do\s+not|don['’]t)\s+(?:accept|agree\s+to|intend\s+to)\b"
    r"|我拒绝|我不打算|我没法|我无法|我不接受|我不同意接手"
    r"|不接|撤回|取消|不能接|我不能|接不了|我不会|我不负责|我来不了|我来不及|我绝不|我不再",
    re.I,
)
CANCELLATION_TASK = re.compile(r"\b(?:cancel\w*|withdraw\w*)\b|取消|撤回", re.I)
KEEP_ACTION = re.compile(
    rf"(?:(?:\bwill|\bI['’]ll){NEGATIVE}|\bwon['’]t)\s+(?:cancel|withdraw)\b"
    r"|(?:我)?(?:不会|绝不|不再|不)(?:取消|撤回)",
    re.I,
)
PROPOSE = re.compile(
    r"\b(should|could|maybe|can [^.!?]{1,60} take|nominate|suggest)\b|建议|可以让|提议|要不", re.I
)
CONDITION = re.compile(
    r"\b(if|unless|provided|once|pending)\b|如果|除非|只要|前提(?!交|供|报|审|出)|等到|才会", re.I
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


def withdrawal_signal(task, text):
    """Do not read a promise to keep a plan as cancelling a separate task."""
    if not CANCELLATION_TASK.search(task):
        text = KEEP_ACTION.sub(" ", text)
    return bool(WITHDRAW.search(text))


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


# A deadline may be quoted accurately from the *old* side of a correction.
# Only flag a direction we can read. Two dates alone can describe a range.
MOVE = re.compile(
    r"\b(?:mov(?:e[ds]?|ing)|chang(?:e[ds]?|ing)|push(?:ed|ing)?|"
    r"shift(?:ed|ing)?|reschedul(?:e[ds]?|ing)|postpon(?:e[ds]?|ing))\b|改期|调整|推迟|延期|提前",
    re.I,
)
OLD_FIRST = re.compile(
    r"(?:(?:is|was|has been)\s+)?(?:moved|changed|shifted|pushed|rescheduled|postponed)\s+to"
    r"|(?:已|再|现在|现)?(?:改|改期|调整|变更|推迟|提前|延)(?:到|至|为|成)", re.I
)
NEW_FIRST = re.compile(
    r"instead of|rather than|replaces|"
    r"(?:is (?:the )?(?:new |final )?(?:deadline|date|target)[, ]+)?not|"
    r"(?:(?:发送?|提交|交付|完成|上交|更新|发布)[，,]?\s*)?(?:而不是|不是|不再按)|替代|取代",
    re.I,
)
VOID_AFTER = re.compile(
    r"\s*(?:(?:is |was )?no longer (?:the |our |a )?(?:target|deadline|date|valid|applies)\b"
    r"|(?:已|已经)?(?:作废|取消(?=$|[了，。；！\s])|失效|不再(?:适用|有效|算数)))", re.I
)
NEGATED_MOVE = re.compile(
    r"(?:\bnot|n['’]t|\bnever)\s+(?:(?:going to|want to|agree to|be|actually)\s+)?(?:mov|chang|push|shift|reschedul|postpon)"
    r"|(?:不|别|没有|未)(?:要|再|同意|打算)?(?:改|调整|推迟|提前|延)", re.I
)


def day_key(text):
    """Compare known day phrases without the optional on/by preposition."""
    return re.sub(r"^(?:by|on)\s+", "", text.casefold())


def date_changes(text, dates):
    """Yield explicit old/new pairs in speaking order, never a computed date."""
    if NEGATED_MOVE.search(text) or "?" in text or "？" in text:
        return
    # Keep the order when one edit cancels a date and the next restores it.
    for index, first in enumerate(dates):
        if VOID_AFTER.match(text, first.end()):
            yield day_key(first.group()), None
            continue
        if index + 1 == len(dates):
            break
        second = dates[index + 1]
        link = text[first.end():second.start()].strip(" \t,，")
        left, right = day_key(first.group()), day_key(second.group())
        if left == right:
            continue
        prefix = re.split(r"[.!?。！？;；]", text[max(0, first.start() - 96):first.start()])[-1]
        if NEW_FIRST.fullmatch(link):
            yield right, left
        elif OLD_FIRST.fullmatch(link) or (
            link.casefold() in ("to", "到", "至")
            and MOVE.search(prefix)
        ):
            yield left, right


# In a later turn the speaker may give only the replacement date. Restrict
# such edits to a single distinct day and an explicit change to this action.
EDIT_VERB = r"(?:moved|changed|shifted|pushed|postponed|rescheduled|delayed)"
EDIT_NOW = r"(?:moving|changing|shifting|pushing|postponing|rescheduling|delaying)"
EDIT_PREFIX = re.compile(
    rf"(?:(?:(?:I|we)(?:['’]ve| have)? )?{EDIT_VERB}|(?:I(?: am|['’]m)|we(?: are|['’]re)) {EDIT_NOW})"
    r"(?: (?P<object>(?!back (?:to|until|for)\b).{1,60}?))?"
    r"(?: back)? (?:to|for|until)"
    rf"|(?P<subject>.{{1,60}}?) (?:(?:has been|was|is|got) )?{EDIT_VERB}(?: back)? (?:to|for|until)"
    r"|(?P<updated>.{1,60}?) is now"
    r"|(?:(?:我|我们)(?:已|已经)?把)?(?P<topic>.{0,32}?)(?:已|已经)?"
    r"(?:改期|改|延|延期|调整|推迟|延后|提前|变更)(?:到|至|为|成|回)",
    re.I,
)
NEW_DEADLINE = re.compile(
    r"(?:the )?(?:new|revised|updated) (?:due date|deadline|date)(?: is)?"
    r"|(?:新的?|最新的?|更新后的?)(?:截止日期|截止日|期限|截止时间)(?:是|为)?", re.I
)
DATE_SUBJECT = re.compile(
    r"(?:(?:the|our|this|that|its|my) )?(?:deadline|due date|date|task)|it|this|that"
    r"|(?:这项任务的?)?(?:截止(?:日(?:期)?|时间)?|日期|时间|期限)|它|这件事", re.I
)
REQUEST_EDIT = re.compile(
    r"please (?:move|shift|change|reschedule|postpone) (?:my|the|our) (?:deadline|due date) to"
    r"|请(?:把|将)?(?:我的)?(?:截止时间|日期|截止日(?:期)?)?(?:改|推迟|延)(?:到|至|为)", re.I
)
RECOMMIT = re.compile(r"I(?:['’]ll| will) (\w+) (?:it|them|this|that)", re.I)


def restates_action(task, before, after):
    """Require both a change cue and a renewed promise about the same action."""
    if re.fullmatch(r"(?:延期|改期|调整)后[，,]?\s*我(?:会|将)(?:在|于)?", before):
        return len(after) >= 2 and after[:2] in task
    parts = re.split(r"[.!;,:]", before)
    action = RECOMMIT.fullmatch(parts[-1].strip())
    if not action or not re.search(r"\b" + re.escape(action[1]) + r"\b", task, re.I):
        return False
    return bool(re.fullmatch(r"I (?:need|have) to (?:reschedule|postpone)", parts[0], re.I)
                or re.match(r"\s+after all[.!]?\s*$", after, re.I))


def later_deadline(task, text, dates):
    """Return (day, is_request) only for an explicit edit or request."""
    if (not dates or NEGATED_MOVE.search(text) or WITHDRAW.search(text)
            or "?" in text or "？" in text):
        return None
    day = day_key(dates[0].group())
    if any(day_key(d.group()) != day for d in dates[1:]):
        return None
    before = text[:dates[0].start()].strip(" \t:：,，")
    before = re.sub(r"^(?:actually|correction|no|不|不对|更正|纠正一下)[,，:：]\s*", "", before, flags=re.I)
    if REQUEST_EDIT.fullmatch(before):
        return day, True
    if NEW_DEADLINE.fullmatch(before) or restates_action(task, before, text[dates[0].end():]):
        return day, False
    match = EDIT_PREFIX.fullmatch(before)
    if not match:
        return None
    subject = next((part for part in match.groups() if part), "")
    if not subject or DATE_SUBJECT.fullmatch(subject):
        return day, False
    # A named item must occur in the requested task. Do not carry over a
    # rescheduled interview, for example, to a draft about a different item.
    item = re.sub(r"^(?:the|our|this) ", "", subject.casefold())
    item = re.sub(r"(?: due date| deadline|的截止日期|的截止时间)$", "", item)
    if len(item) < 2:
        return None
    if re.search(r"[\u3400-\u9fff]", item):
        related = item in task.casefold()
    else:
        related = re.search(r"\b" + re.escape(item) + r"\b", task.casefold())
    return (day, False) if related else None


def due_cautions(task, turns, answer):
    due = answer["due"]
    if not due:
        return []
    ids, speaker = set(answer["evidence"]), answer["owner"]
    quotes = [t for t in turns if t["id"] in ids and due in t["text"]]
    if not any(t["speaker"] == speaker for t in quotes):
        return [{"code": "due_only_other_speaker", "evidence": [t["id"] for t in quotes]}]
    if not DATE_WORD.fullmatch(due):
        return []
    wanted = day_key(due)
    replaced = None
    requested = None
    previously_cited = False
    for turn in turns:
        text = turn["text"]
        if turn["speaker"] != speaker or any(wording_cautions(text)) or REPORTED_SPEECH.search(text):
            continue
        dates = list(DATE_WORD.finditer(text))
        changed = False
        for old, new in date_changes(text, dates):
            changed = True
            if old == wanted or new == wanted:
                replaced = turn["id"] if old == wanted else None
                requested = None
        cited_day = turn["id"] in ids and any(day_key(d.group()) == wanted for d in dates)
        if (previously_cited or cited_day) and not changed:
            revision = later_deadline(task, text, dates)
            if revision is not None:
                day, is_request = revision
                if is_request:
                    # Neither an old date nor a requested new one is confirmed by the request.
                    if cited_day or day != wanted:
                        requested = turn["id"]
                else:
                    requested = None
                    replaced = None if day == wanted else turn["id"]
        previously_cited = previously_cited or cited_day
        # A direct, cited return to the original day can supersede an earlier edit.
        if (not changed and len(dates) == 1 and turn["id"] in ids and day_key(dates[0].group()) == wanted
                and ACCEPT.search(text) and not WITHDRAW.search(text)
                and not text.rstrip().endswith(("?", "？"))):
            requested = replaced = None
    if replaced:
        return [{"code": "due_replaced", "evidence": [replaced]}]
    if requested:
        return [{"code": "due_change_requested", "evidence": [requested]}]
    return []


def commitment_cautions(task, turns, answer):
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
        if withdrawal_signal(task, text):
            # Even a single turn can start with "I'll" and end in a refusal.
            withdrawal = {
                "code": "cited_withdrawal" if cited else "uncited_withdrawal",
                "evidence": [key],
            }
        elif cited and ACCEPT.search(text) and not signals:
            withdrawal = None
    if withdrawal:
        findings.append(withdrawal)
    findings.extend(due_cautions(task, turns, answer))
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
            "withdrawal_signal": withdrawal_signal(task, text),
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
    task, turns = validate(doc)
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
        commitment_cautions(task, turns, answer)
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
