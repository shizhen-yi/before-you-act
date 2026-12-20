# Before You Act

[中文](README.zh-CN.md) · [Try the cases](https://shizhen-yi.github.io/shizhen-yi/before-you-act/) · [Inspect the evaluation](eval/RESULTS.md)

**Who can read the answer? Who agreed to do the work?** Two independent Agent Skills for decisions that need a source. Each includes a local Python helper and a fictional case.

**01　Scope Before Search**　[Switch readers](https://shizhen-yi.github.io/shizhen-yi/before-you-act/#scope) · [Download ZIP](https://shizhen-yi.github.io/shizhen-yi/before-you-act/scope-before-search.zip)<br>
“Blue lantern” routes a ticket in Support. In public docs it means a maintenance window. [Can you reuse the saved reply?](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?reader=public&context=public&check=1#scope)

**02　Meeting Ownership**　[Follow five turns](https://shizhen-yi.github.io/shizhen-yi/before-you-act/#meeting) · [Download ZIP](https://shizhen-yi.github.io/shizhen-yi/before-you-act/meeting-ownership.zip)<br>
Jo backs out. Mina takes over, then changes Friday to Monday. Two lines establish the final commitment.

Jordan speaks last in both meetings. [Who posts the report?](https://shizhen-yi.github.io/shizhen-yi/before-you-act/pairs.html) Change one line and decide again.

Two rules both score 5/16. [Find the two new mistakes](https://shizhen-yi.github.io/shizhen-yi/before-you-act/compare.html) and read the lines that settle them. Test your extractor on [eight fictional pairs](https://huggingface.co/datasets/zackshizhenyi/meeting-owner-pairs), then compare two JSONL files in the [same tool on Hugging Face Spaces](https://huggingface.co/spaces/zackshizhenyi/meeting-owner-pairs) or [run the Python scorer](eval/owner-pairs/README.md).

## Try it locally

Python 3.9+ and the standard library. No account or model needed to run the examples.

```sh
git clone https://github.com/shizhen-yi/before-you-act.git
cd before-you-act
python3 skills/scope-before-search/scripts/scope.py skills/scope-before-search/examples/demo.json
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/demo.json \
  --check skills/meeting-ownership/examples/proposed.json
```

To install just one Skill, copy its folder from [skills](skills/) into your agent's skills directory. For Codex, use `~/.codex/skills/<skill-name>/SKILL.md`. For a ZIP, [verify the checksum](docs/SHA256SUMS.txt) and extract into a new directory named after the Skill. Read the scripts before using them with your own data.

## Scope Before Search

Run the [lookup](skills/scope-before-search/SKILL.md) on the trusted side. Your host supplies the audience, grants and date. Keep the store out of the model context. Send only the permitted result and the question. An exact term lookup on structured records cannot enforce identity or replace your authorization service.

Change `audience` to `public` and `grants` to `[]` in a copy of the [example](skills/scope-before-search/examples/demo.json). Keep the requested team scope. The output becomes `{"decision":"handoff","evidence":[],"text":null}`. Change the scope to `public` too and the public maintenance note is available.

### [The customer can get an answer. Can you send the saved reply?](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?reader=public&context=public&check=1#scope)

```sh
python3 skills/scope-before-search/scripts/scope.py skills/scope-before-search/examples/public.json \
  --check skills/scope-before-search/examples/saved.json
```

Expect `{"reuse":false,"decision":"answer"}` and exit 1. The public note explains a maintenance window. The saved reply describes an internal routing instruction. Swap `public.json` for `demo.json` and run again. Both the text and source ID now match, so `reuse` becomes `true` and the command exits 0.

Run this on the trusted host with current records and permissions. The check prints only the verdict and current decision. On exit 1 discard the saved reply. To get the current result, repeat the lookup without `--check` and its argument. Exit 2 means check the input. This compares the exact lookup output and cannot validate a paraphrase or an entire chat.

## Meeting Ownership

Run the second command without `--check` and its argument to see the [timeline](skills/meeting-ownership/examples/demo.json). The [Skill](skills/meeting-ownership/SKILL.md) asks for one action at a time. The helper flags phrases for review and checks whether a proposed owner and deadline occur on cited lines. A refusal can also contain both. Read the words before committing to an assignment.

> **m4 · Mina**　I’ll take over. I’ll refresh the spring deck and send it to the client Friday.
>
> **m5 · Mina**　One change. I’ll send it Monday instead of Friday.

Line 5 alone loses the action. Line 4 alone leaves the wrong date. [See the proposed answer](skills/meeting-ownership/examples/proposed.json). Neither helper creates tasks or sends messages.

### [Friday appears twice. Should it go in the minutes?](https://shizhen-yi.github.io/shizhen-yi/before-you-act/#deadline)

```sh
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/demo.json \
  --check skills/meeting-ownership/examples/stale-due.json --fail-on-caution
```

**Expect exit 3.** Both citations are real. `due_replaced` points to m5, where Mina moves the deadline to Monday. Try `other-due.json` and the checker points to m2. Of the two speakers cited, only Jo mentions Thursday. Try `proposed.json` for Monday and the command exits 0.

[What if Mina just says “The deadline moved to Monday”?](https://shizhen-yi.github.io/shizhen-yi/before-you-act/#revision) Replace `demo.json` with `revised.json` in the command above. Even though she never repeats Friday, 1.2.1 flags m5 for review and leaves your draft untouched.

### [Who promised to send the notes on Friday?](https://shizhen-yi.github.io/shizhen-yi/before-you-act/#caution)

> **q1 · Mina**　Jo said, “I’ll send the meeting notes Friday.”
>
> **q2 · Mina**　I can’t take this one.

Try a [draft that assigns Friday to Mina](skills/meeting-ownership/examples/misassigned.json). Her name and the day both appear in the transcript. Did she agree?

```sh
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/reported.json \
  --check skills/meeting-ownership/examples/misassigned.json --fail-on-caution
```

**Expect exit 3.** The citations line up (`ok: true`). The first line quotes Jo, and Mina declines in the second. Leave the owner open and ask Jo to confirm. The optional flag stops on wording cautions, including possible conditions, suggestions, ability statements and missed withdrawals. Without it a valid structure exits 0. Always check the transcript for consent.

### The quote is real. Is the promise still current?

> **b1 · Sam**　I will send the brief on Friday.
>
> **b2 · Sam**　The handoff changed. I will no longer send the brief.
>
> **b3 · Jo**　I can help on Friday.

The [draft](skills/meeting-ownership/examples/first-only.json) cites only b1. Check it against the [whole exchange](skills/meeting-ownership/examples/changed.json).

```sh
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/changed.json \
  --check skills/meeting-ownership/examples/first-only.json --fail-on-caution
```

Expect exit **3** and `uncited_withdrawal` pointing to b2. The original quote still exists. Sam has stepped back and Jo has offered help. Leave the owner open until someone accepts the handoff.

## Check the evidence

The original study used both Skills at 1.0.0. [Saved answer checks for Scope Before Search 1.1.0](tests/test_reuse.py) run separately. [Meeting Ownership 1.1.1 has separate regression tests](tests/test_cautions.py). See also the [deadline checks for 1.2.0 and 1.2.1](tests/test_deadlines.py).

The same model scored **24/24 in both arms** on a fresh set. Both scored **17/24** on an earlier set with flawed references. No accuracy gain was observed. Across the two sets the filter kept ten restricted records out of the model input. A separate counterexample shows how a nomination can still pass a citation check. [Review the results and limits](eval/RESULTS.md)

```sh
python3 -m unittest discover -s tests
python3 tools/examples.py
python3 tools/replay.py
python3 tools/boundaries.py
```

[Task and formats](eval/task.md) · [Scoring protocol](eval/protocol.md) · [MIT](LICENSE)
