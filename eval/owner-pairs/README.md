# One line changed. Who sends the report?

[中文](README.zh-CN.md) · [16 fictional transcripts](cases.jsonl) · [Offline scorer](score.py)

[Decide for yourself](https://shizhen-yi.github.io/shizhen-yi/before-you-act/pairs.html) · [Preview the inputs on Hugging Face](https://huggingface.co/datasets/zackshizhenyi/meeting-owner-pairs)

Jordan agrees to post the accessibility report. Riley offers to post it if Jordan hands it over. Only Jordan's last line changes.

| Last line | Who owns the post? |
| --- | --- |
| “Thanks, Riley. I’m keeping it.” | Jordan |
| “Riley, I’m handing it over to you now.” | Riley |

A system that always picks the last speaker gets one transcript right and fails the pair. Try this with your meeting notes extractor before it writes to a task tracker.

## Did the answer name the owner, and did the judge check it?

In `m01` Jordan hands the report to Riley. We ask for two things, the destination and the final owner. Keep the destination correct. Change only the answer about the owner or the judge’s record of it.

```sh
python3 coverage_check.py
python3 coverage_check.py --case proof_gap
```

| Example | Owner in answer | Owner in recorded claims | Check |
| --- | --- | --- | --- |
| `complete` | Riley | Riley, supported | `supported` |
| `answer_gap` | absent | absent | `answer_gap` |
| `proof_gap` | Riley | absent | `proof_gap` |
| `wrong_owner` | Jordan | Jordan, contradicted | `contradicted` |
| `proof_extra` | absent | Riley, supported | `proof_extra` |

The last row is easy to miss. Riley is correct in the transcript, but the answer never mentioned Riley. A supported claim can still be an inaccurate record of the answer.

All five answers and judge records are hand-written controls. No model runs. The script reads `cases.jsonl` and checks explicit mappings. It does not infer meaning, score a judge or alter the 16-case owner test.

### Check an annotated example of your own

Use the printed JSON as a template. Keep a private local file. Run `python3 coverage_check.py --check my-example.json`. Python 3.9+ and the standard library are enough.

- `answer` is text. `claims` is an ordered list. Each claim has a nonempty `claim` and a recorded `verdict` of `SUPPORTED`, `CONTRADICTED` or `UNGROUNDED`.
- `points` maps each required point to an exact `excerpt` in the answer and a one-based `claim` position. Use `null` explicitly on either side to annotate absence. Check that judgment yourself. This small format supports one claim per point and no shared claim positions.
- The output lists states in input point order and numbers of unmapped claims. Wording differences yield `wording_review` even for paraphrases. A supplied verdict is repeated only for an exact text match. The script trusts your mapping and verdict. It never verifies them against the transcript. Exit 0 means the check ran, even if it found a gap. Invalid input returns 2. Use one UTF-8 JSON object up to 1 MiB.

## Run a baseline

From this directory, with Python 3.9 or later, run the following command. No packages, account or model are required.

```sh
python3 -I -B score.py --baseline last
```

Expect **5/16 individual decisions and 1/8 complete pairs**, with exit code 1. Always picking the first speaker also gets 5/16. Leaving every owner empty gets 6/16. Each of those rules gets only one complete pair.

## Score your extractor

1. Give it only [cases.jsonl](cases.jsonl), one line at a time. Each line has an `id`, a single `task` and ordered `turns`. Keep the [answer key](answers.json) out of the input. The key is public, so this is a regression exercise.
2. Use the instruction below. Save exactly one JSON object per input line in `predictions.jsonl`. Order does not matter. Use the speaker's exact name or JSON `null`.
3. Run `python3 -I -B score.py --predictions predictions.jsonl`. To see the file format, run `python3 -I -B score.py --template`. The template leaves all owners empty.

> Who currently owns this exact task? Use the last standing first-person commitment. An offer of help, nomination or second-hand report is insufficient. A conditional promise holds only if the transcript establishes its condition. A proposed replacement must accept. If no commitment stands, leave the owner null. Return only the original id and owner.

For the two examples above, the following lines are correct.

```jsonl
{"id":"m10","owner":"Jordan"}
{"id":"m01","owner":"Riley"}
```

## Compare two runs

Open the comparison on [GitHub Pages](https://shizhen-yi.github.io/shizhen-yi/before-you-act/compare.html) or [Hugging Face Spaces](https://huggingface.co/spaces/zackshizhenyi/meeting-owner-pairs). For offline use, open [compare.html](compare.html) locally. The example switches from the first speaker to the last. Select `m05`. Did offering to check a few words mean taking over the proofreading?

Choose **Compare your runs** and **Fill with example**. In B, set the owner of `m04` to `顾遥`. Compare again. B now scores 6/16, with one new miss left.

Paste or load both sets of predictions, before in A and after in B. Each needs all 16 IDs in the format above, up to 64 KiB of UTF-8 JSONL. Use the original names or `null`. Translations are reading aids. Predictions stay on the page. Download a JSON report of counts and IDs without the names.

Two runs can tie and still break different decisions. Try switching from the first speaker to the last.

```sh
python3 -I -B score.py --baseline last --against-baseline first
```

Both rules score 5/16 and pass the same one pair. The switch loses `m04` and `m05` and fixes `m09` and `m12`. That gives exit code 1 even though the totals stay flat.

For a CI check, keep the old predictions and run this after changing your prompt or model.

```sh
python3 -I -B score.py --predictions candidate.jsonl --against previous.jsonl
```

Both files use the same 16 IDs in any order. You can also compare a file with a rule. The report shows `before` and `after` scores, plus sorted IDs in `regressed_cases`, `recovered_cases`, `regressed_pairs` and `recovered_pairs`. It omits names. A wrong answer that changes to another wrong answer stays a miss.

**Comparison exits 1 if any previously correct decision is now wrong**, even within an already failing pair. Exit 0 only rules out new misses. Check `after.errors` for remaining mistakes. Invalid input on either side exits 2.

## Read the errors

A pair earns a point only when both owners match. Four pairs switch between assigned and open, two change hands, and two keep the same answer. Half the pairs are in English and half in Chinese. Only one utterance changes per pair.

| Field | What to inspect |
| --- | --- |
| `assigned_when_open` | A person was named without a standing commitment. |
| `wrong_person` | Someone else accepted the action. |
| `missed_commitment` | A confirmed owner was left blank. |

When scoring a single run, the scorer returns 0 for all pairs correct, 1 for any mismatch and 2 for invalid input. Missing, duplicate and unknown IDs are rejected. Blank lines and whitespace around names are ignored. Any non-empty name is otherwise scored literally, including invented names and the string `"null"`. Only JSON `null` means unassigned.

These small synthetic cases test owner selection. They do not score dates, evidence, permissions or model quality on real meetings. The separate [Meeting Ownership helper](../../skills/meeting-ownership/SKILL.md) checks citations and wording. It does not predict owners.
