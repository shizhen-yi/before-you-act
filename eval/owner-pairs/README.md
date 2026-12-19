# One line changed. Who sends the report?

[中文](README.zh-CN.md) · [16 fictional transcripts](cases.jsonl) · [Offline scorer](score.py)

Jordan agrees to post the accessibility report. Riley offers to post it if Jordan hands it over. Only Jordan's last line changes.

| Last line | Who owns the post? |
| --- | --- |
| “Thanks, Riley. I’m keeping it.” | Jordan |
| “Riley, I’m handing it over to you now.” | Riley |

A system that always picks the last speaker gets one transcript right and fails the pair. Try this with your meeting notes extractor before it writes to a task tracker.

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

## Read the errors

A pair earns a point only when both owners match. Four pairs switch between assigned and open, two change hands, and two keep the same answer. Half the pairs are in English and half in Chinese. Only one utterance changes per pair.

| Field | What to inspect |
| --- | --- |
| `assigned_when_open` | A person was named without a standing commitment. |
| `wrong_person` | Someone else accepted the action. |
| `missed_commitment` | A confirmed owner was left blank. |

The scorer returns 0 for all pairs correct, 1 for any mismatch and 2 for invalid input. Missing, duplicate and unknown IDs are rejected. Blank lines and whitespace around names are ignored. Any non-empty name is otherwise scored literally, including invented names and the string `"null"`. Only JSON `null` means unassigned.

These small synthetic cases test owner selection. They do not score dates, evidence, permissions or model quality on real meetings. The separate [Meeting Ownership helper](../../skills/meeting-ownership/SKILL.md) checks citations and wording. It does not predict owners.
