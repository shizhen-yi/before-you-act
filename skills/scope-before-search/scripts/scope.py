#!/usr/bin/env python3
"""Filter synthetic knowledge records before exact-term retrieval."""

import json
import re
import sys
from datetime import date
from pathlib import Path


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _day(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{field} must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be YYYY-MM-DD") from exc


def _visible(doc, data):
    if doc.get("level") == "public":
        return True
    if doc.get("level") != "internal" or data["audience"] != "internal":
        return False
    return doc.get("scope") in data["grants"]


def resolve(data):
    if not isinstance(data, dict) or data.get("type") != "K":
        raise ValueError("expected a K lookup")
    audience = data.get("audience")
    if audience not in ("public", "internal"):
        raise ValueError("audience must be public or internal")
    grants = data.get("grants")
    if not isinstance(grants, list) or any(
        not isinstance(x, str) or not x or x.strip() != x for x in grants
    ):
        raise ValueError("grants must be a list of strings")
    term = _text(data.get("term"), "term").casefold()
    as_of = _day(data.get("as_of"), "as_of")
    requested_scope = data.get("scope")
    if requested_scope is not None:
        if _text(requested_scope, "scope") != requested_scope:
            raise ValueError("scope must not have surrounding whitespace")
    docs = data.get("docs")
    if not isinstance(docs, list):
        raise ValueError("docs must be a list")
    visible = []
    for doc in docs:
        if not isinstance(doc, dict):
            raise ValueError("each doc must be an object")
        if not _visible(doc, {"audience": audience, "grants": grants}):
            continue
        scope = _text(doc.get("scope"), "doc.scope")
        if scope != doc["scope"]:
            raise ValueError("scope must not have surrounding whitespace")
        terms = doc.get("terms")
        if not isinstance(terms, list) or any(not isinstance(x, str) for x in terms):
            raise ValueError("doc.terms must be a list of strings")
        if requested_scope is not None and scope != requested_scope:
            continue
        if term not in {x.strip().casefold() for x in terms}:
            continue
        start = _day(doc.get("from"), "doc.from")
        until = doc.get("until")
        if until is not None and _day(until, "doc.until") <= as_of:
            continue
        if start > as_of:
            continue
        _text(doc.get("id"), "doc.id")
        _text(doc.get("text"), "doc.text")
        visible.append((doc, start))
    if not visible:
        return {"decision": "handoff", "evidence": [], "text": None}
    ids = [doc["id"] for doc, _ in visible]
    if len(ids) != len(set(ids)):
        return {"decision": "handoff", "evidence": [], "text": None}
    scopes = {doc["scope"] for doc, _ in visible}
    if requested_scope is None and len(scopes) > 1:
        return {"decision": "clarify", "evidence": [], "text": None}
    latest_start = max(start for _, start in visible)
    latest = [(doc, start) for doc, start in visible if start == latest_start]
    if len({doc["text"] for doc, _ in latest}) > 1:
        return {"decision": "handoff", "evidence": [], "text": None}
    doc = latest[0][0]
    return {"decision": "answer", "evidence": [doc["id"]], "text": doc["text"]}


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def main():
    if len(sys.argv) != 2:
        print("usage: scope.py INPUT.json", file=sys.stderr)
        return 2
    try:
        data = json.loads(
            Path(sys.argv[1]).read_text(encoding="utf-8"),
            object_pairs_hook=unique_fields,
        )
        print(json.dumps(resolve(data), ensure_ascii=False, separators=(",", ":")))
        return 0
    except (OSError, ValueError, TypeError, RecursionError):
        print("invalid lookup input or unreadable file", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
