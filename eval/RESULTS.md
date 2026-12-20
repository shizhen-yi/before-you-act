# What changed before the model answered?

[English guide](../README.md) · [中文说明](../README.zh-CN.md) · [Protocol](protocol.md) · [Exact contract](task.md)

**Replay uses the original helpers.** Both studies ran with [Scope Before Search 1.0.0](scope-before-search-1.0.0.zip) and [Meeting Ownership 1.0.0](meeting-ownership-1.0.0.zip). `tools/replay.py` checks both archives and the frozen file list before reconstructing the prompts in a temporary directory. The [saved answer check](../tests/test_reuse.py) and [meeting cautions](../tests/test_cautions.py) have separate rule tests. Their effect on model accuracy has not been measured.

**复测使用当时的版本。** 两次盲测都使用两个 Skill 的 1.0.0 版。回放会核对两个原始压缩包和每份冻结文件，再在临时目录重建提示词。旧答复核和会议提醒单独做了规则测试，未用新版重跑模型。

**No accuracy lead in either run.** The measurable difference was which records reached the model. The local filter kept ten restricted records out of the assisted user prompts across both sets. A citation checker caught broken references but also accepted a plausible, wrong attribution.

**两套盲测均打平。** 原题库存在参考答案错误，保留原分。重新出题后，两组都是 24/24。这次能验证的收益是减少模型接触的受限材料，以及在会议结论交付前定位部分引用错误。没有证据证明 Skill 提高了答题准确率。

## Paired results

Each set contains twelve knowledge lookups and twelve meeting actions. Each workflow has six English and six Chinese cases. One fresh thread per reply, 96 saved replies in total. Both arms used the same model (`gpt-6.3-astra`, low effort) and detailed rules. Plain saw the original synthetic records. Assisted received the relevant Skill and the local helper result. Only assisted retrieval withheld the document list. The meeting transcript was available in both arms.

| Set and workflow | Plain exact | Assisted exact | Both passed | Plain only | Assisted only | Both missed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original · lookup | 10/12 | 10/12 | 10 | 0 | 0 | 2 |
| Original · meeting | 7/12 | 7/12 | 6 | 1 | 1 | 4 |
| **Original total** | **17/24** | **17/24** | 16 | 1 | 1 | 6 |
| Replication · lookup | 12/12 | 12/12 | 12 | 0 | 0 | 0 |
| Replication · meeting | 12/12 | 12/12 | 12 | 0 | 0 | 0 |
| **Replication total** | **24/24** | **24/24** | 24 | 0 | 0 | 0 |

Decision label alone, ignoring all other fields, scored 20/24 plain and 21/24 assisted on the first set, then 24/24 each. In every comparison, the exact score counts all fields, including the evidence set and verbatim time phrase.

## Why a second set?

The first run exposed reference defects. Neither reply was repaired. The original grades remain available.

- **K04** grants only ops. The key assumes two visible teams. Both answers correctly used the one eligible team.
- **K06** has two different effective dates. Both chose the newer text. The key assumes a tie.
- **M02** requires “Wednesday” where both replies preserved “by Wednesday”. **M04** and **M05** penalize shorter evidence sets despite an instruction to cite minimally.
- **M06** is the plain-only pass. The assisted reply cited the decision without the second speaker's offer to check evidence. **M11** is the assisted-only pass. The later phrasing could indicate a pause. **M10** leaves room to dispute whether a refusal cancels the task.

A separate writer drafted a new set. Reviewers independently solved the opposite workflow's draft from the contract. Before any new inference the coordinator resolved disagreements, rewrote ambiguous turns, added distractors, checked lookup eligibility and froze accepted citation alternatives. Both runs used the same frozen Skill, helper, prompts, contract and scorer. Scores from these different sets cannot be interpreted as improvement over time.

The scorer received random tags, case IDs and replies. The mapping to arms was joined after grading. Solvers could see their extra context. This was a masked comparison with a fixed answer key, with no independent human panel. The small synthetic tasks and a ceiling score leave generalization open.

## What the local tools can check

These diagnostics were added after the runs. They do not change the scores.

- **Lookup.** The original plain prompts contained three restricted records and the replication contained seven. No corresponding quoted ID or record text occurred in the assisted user prompts. The audit rebuilds prompts and compares their hashes. It tests this data path only. Trustworthy host permissions remain essential. Never send an unrestricted real store to a model to recreate the control.
- **Meeting.** All 24 reference proposals passed the structural check. Replacing IDs, duplicating citations or substituting absent speakers and dates produced 32 + 38 invalid proposals. All 70 were rejected. These are deliberate corruptions, separate from model replies.
- **Counterexample.** In the [five-line demo](https://shizhen-yi.github.io/shizhen-yi/before-you-act/#meeting), Mina says Jo could send a deck Thursday. Citing the first line as evidence that Mina personally agreed to Thursday passes the structural check. There is no such commitment. Read the original sentence.

## Inspect or replay

| Set | Frozen inputs | Saved replies | Scoring | Unmask |
| --- | --- | --- | --- | --- |
| Original | [Cases](data/questions.json) · [Gold](data/gold.json) · [Hashes](data/freeze.json) | [Masked](data/masked.json) | [Grades](data/grades.json) | [Key](data/key.json) · [Totals](data/summary.json) |
| Replication | [Cases](retest/questions.json) · [Gold](retest/gold.json) · [Hashes](retest/freeze.json) | [Masked](retest/masked.json) | [Grades](retest/grades.json) | [Key](retest/key.json) · [Totals](retest/summary.json) |

From the repository root, run `python3 tools/replay.py` and `python3 tools/boundaries.py`. This checks saved replies without calling a model. [Prompt construction](prompts.py) includes model settings and shared instructions. [Scoring](score.py) reads anonymous replies first. The experiment tests the full assisted workflow. It does not isolate the effect of the Skill text, evaluate real access enforcement or measure user adoption.
