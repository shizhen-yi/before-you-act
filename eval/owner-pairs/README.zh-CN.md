# 只改一句话，谁来发报告？

[English](README.md) · [16 段虚构会议](cases.jsonl) · [离线评分脚本](score.py)

[先判断两场会议里的责任人](https://shizhen-yi.github.io/shizhen-yi/before-you-act/pairs.html?lang=zh) · [在 Hugging Face 查看输入](https://huggingface.co/datasets/zackshizhenyi/meeting-owner-pairs)

Jordan 已经答应发无障碍测试报告。Riley 说，只要 Jordan 现在交接，就由自己来发。两场会议只有 Jordan 最后一句不同。

| 最后一句，译文 | 谁负责发报告 |
| --- | --- |
| “谢谢，Riley。还是我来。” | Jordan |
| “Riley，现在交给你了。” | Riley |

两场会议最后发言的人都是 Jordan。总选最后发言的人，只能答对其中一场，这一组得零分。

## 答案写了谁，评审又核对了谁？

在 `m01` 中，Jordan 把发报告的任务交给 Riley。问题要求写清发布渠道和最终责任人。五个例子里发布渠道都答对了，只改责任人的回答或评审记录。

```sh
python3 coverage_check.py
python3 coverage_check.py --case proof_gap
```

| 例子 | 答案里的责任人 | 评审记录里的责任人 | 检查结果 |
| --- | --- | --- | --- |
| `complete` | Riley | Riley，有依据 | `supported` |
| `answer_gap` | 没写 | 没提及 | `answer_gap` |
| `proof_gap` | Riley | 漏查 | `proof_gap` |
| `wrong_owner` | Jordan | Jordan，与原文矛盾 | `contradicted` |
| `proof_extra` | 没写 | Riley，有依据 | `proof_extra` |

最后一行容易漏看。原始会议确实把任务交给 Riley，答案却只写了渠道。评审凭会议内容补出了正确人名，反而掩盖了答案的缺项。

这五份回答和评审记录均为手工构造的对照。脚本读取 `cases.jsonl`，按标注核对，不调用模型，不判断评审水平。原有 16 题责任人评分保持不变。

### 换成自己的标注

按打印的 JSON 准备一份本地私有文件，运行 `python3 coverage_check.py --check my-example.json`。只需 Python 3.9 或更高版本和标准库。

- `answer` 填回答全文。`claims` 按顺序列出评审记录。每项的 `claim` 是非空陈述，`verdict` 填评审给出的 `SUPPORTED`、`CONTRADICTED` 或 `UNGROUNDED`。
- `points` 的每个要点对应一句原文 `excerpt` 和一条从 1 开始的评审序号 `claim`。确认某一侧缺失后，明确填 `null`。一个要点只对应一条评审记录，记录序号不能复用。
- 输出按输入顺序列出各要点状态及未关联的评审序号。改写或措辞不同也会标为 `wording_review`，只有逐字一致才沿用评审结论。对应关系、缺项与结论均需自行核实，脚本不会回读会议来判断真伪。退出码 0 表示检查已运行，仍可能有缺项。输入无效时返回 2。只接受不超过 1 MiB 的单个 UTF-8 JSON 对象。

## 先试一条简单规则

进入本目录，使用 Python 3.9 或更新版本运行下方命令。无需账号、模型或第三方包。

```sh
python3 -I -B score.py --baseline last
```

预期答对 **5/16 段，完整通过 1/8 组**，退出码为 1。总选第一位发言人也能答对 5 段，全部留空能答对 6 段，完整通过的都只有一组。

## 换成自己的会议提取工具

1. 每次只输入 [cases.jsonl](cases.jsonl) 的一行。每行包含编号 `id`、一项具体任务 `task` 和按发言顺序排列的 `turns`。请把[答案和理由](answers.json)留到评分时再看。答案已公开，这组题适合做回归检查。
2. 让工具按下方要求作答。把全部 16 条结果保存为 `predictions.jsonl`，每行一个 JSON 对象，顺序不限。负责人用原文姓名，待定用 JSON 的 `null`。
3. 运行 `python3 -I -B score.py --predictions predictions.jsonl`。如需查看格式，运行 `python3 -I -B score.py --template`，会输出一份负责人全部留空的模板。

> 现在谁负责这项具体任务？以仍然有效的本人承诺为准。能帮忙、被提名、别人转述都不够。附带条件的承诺必须有条件已满足的证据。有人提议交接，还要看接手方是否接受。如果没有有效承诺，负责人留空。只返回原编号 id 和负责人 owner。

上面两段的输出如下。

```jsonl
{"id":"m10","owner":"Jordan"}
{"id":"m01","owner":"Riley"}
```

## 比较两次结果

在 [GitHub Pages](https://shizhen-yi.github.io/shizhen-yi/before-you-act/compare.html?lang=zh) 或 [Hugging Face Spaces](https://huggingface.co/spaces/zackshizhenyi/meeting-owner-pairs) 打开同一份对比工具。离线使用时直接打开 [compare.html](compare.html)。示例把任务从一律交给首位发言人改为一律交给末位发言人。选 `m05`，看看许棠说的“帮忙查几个词”是否等于接手校对。

选择“对比两次结果”，点“填入示例”。把 B 中 `m04` 的责任人改为 `顾遥`，再比较一次。B 现在答对 6/16，剩一道新增错题。

也可分别把两份预测粘贴或载入 A 和 B。每份都要包含 16 道题，限 64 KiB 的 UTF-8 JSONL，字段同上。用原文姓名或 `null`，译文仅供阅读。比较完成后可以下载只含编号和计数的 JSON 报告。页面在本机读取预测，无需提交会议内容。

两次总分一样，也可能把原来答对的题答错了。试试把“总选首位发言人”换成“总选末位发言人”。

```sh
python3 -I -B score.py --baseline last --against-baseline first
```

两条规则都答对 5/16 段，完整通过的也都是同一组。换规则后，`m04` 和 `m05` 从对变错，`m09` 和 `m12` 从错变对。即使总分持平，脚本也会返回 1。

改提示词或换模型前，保留上次的预测结果。在持续集成中可以这样检查新版本。

```sh
python3 -I -B score.py --predictions candidate.jsonl --against previous.jsonl
```

两份文件都用相同的 16 个编号，顺序不限。也可以把文件和内置规则对比。报告列出前后得分 `before` 和 `after`，按编号列出退步和恢复的单题（`regressed_cases`、`recovered_cases`）及整组（`regressed_pairs`、`recovered_pairs`），省略姓名。一个错误答案换成另一个错误答案，仍算答错。

**比较模式中，只要有一道题从对变错就返回 1**，即使这一组原本就没通过。返回 0 仅说明没有新增错题，已有错题见 `after.errors`。任一侧输入无效都返回 2。

## 看哪里派错了

两段都答对才算通过一组。四组在有人负责和无人负责之间切换，两组更换负责人，两组答案保持不变。中文和英文各四组，每组只改一句话。

| 字段 | 需要检查的地方 |
| --- | --- |
| `assigned_when_open` | 没人接下任务，却写了负责人。 |
| `wrong_person` | 有人明确接下任务，名字却填错了。 |
| `missed_commitment` | 负责人已经确认，结果还留空。 |

单次评分时，全对返回 0，有错返回 1，输入无效返回 2。缺失、重复或未知编号都会被拒绝。忽略空行和姓名首尾的空白，其他字符按原样计分，编造的名字和字符串 `"null"` 也算填了人。只有 JSON 的 `null` 才代表待定。

这套合成题只核对责任人，不评期限、引用、权限或真实会议的模型表现。[会议责任归属 Skill](../../skills/meeting-ownership/SKILL.md) 另带脚本，用来检查引用和措辞，不会自动决定负责人。
