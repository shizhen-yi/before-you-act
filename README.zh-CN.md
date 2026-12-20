# Before You Act

[English](README.md) · [在线试两个案例](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh) · [查看对照盲测](eval/RESULTS.md)

**这句话能回给客户吗？会上到底谁答应了？** 两个可以分开安装的 Agent Skill，各带一套本地 Python 脚本和虚构样例。

**01　先核权限再检索**　[切换读者](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh#scope) · [下载 ZIP](https://shizhen-yi.github.io/shizhen-yi/before-you-act/scope-before-search.zip)<br>
“蓝灯笼”在客服队列里是转单指令，在公开文档里指维护时段。[换了读者，旧回复还能发吗？](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh&reader=public&context=public&check=1#scope)

**02　核对会议责任人**　[回放五句话](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh#meeting) · [下载 ZIP](https://shizhen-yi.github.io/shizhen-yi/before-you-act/meeting-ownership.zip)<br>
Jo 撤回，Mina 接手，后来又把周五改成周一。两句原话就能说清最后的承诺。

许棠答应帮忙查几个词。[校对退款说明的任务也交给她了吗？](https://shizhen-yi.github.io/shizhen-yi/before-you-act/pairs.html?lang=zh) 改一句话，再判一次。

两条规则都答对了 5/16，却有两道新错题。[看看哪两个人被错派了](https://shizhen-yi.github.io/shizhen-yi/before-you-act/compare.html?lang=zh)。用[中英文各四组虚构会议](https://huggingface.co/datasets/zackshizhenyi/meeting-owner-pairs)测试自己的提取工具，在 [Hugging Face 上的同款工具](https://huggingface.co/spaces/zackshizhenyi/meeting-owner-pairs) 里对比两份 JSONL，也可用 [Python 离线评分](eval/owner-pairs/README.zh-CN.md)。

## 本地跑一遍

示例只用 Python 3.9 及以上版本的标准库。无需账号或模型。

```sh
git clone https://github.com/shizhen-yi/before-you-act.git
cd before-you-act
python3 skills/scope-before-search/scripts/scope.py skills/scope-before-search/examples/demo.json
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/demo.json \
  --check skills/meeting-ownership/examples/proposed.json
```

从 [skills](skills/) 里挑一个目录，整份复制到 Agent 的技能目录。以 Codex 为例，文件位置为 `~/.codex/skills/<技能英文名>/SKILL.md`。若下载 ZIP，先[核对校验码](docs/SHA256SUMS.txt)，再解压到与压缩包同名的新目录。处理自己的资料前先检查脚本。

## 先核权限再检索

让接入系统提供可信的受众、授权和日期，在可信环境中运行[检索脚本](skills/scope-before-search/SKILL.md)。只把问题和允许返回的结果交给模型，完整资料库留在本地。脚本按结构化记录精确匹配术语，身份认证与真实授权仍由接入系统负责。

复制[示例](skills/scope-before-search/examples/demo.json)，把 `audience` 改为 `public`，`grants` 改为 `[]`，保留原来的客服范围。结果是 `{"decision":"handoff","evidence":[],"text":null}`。再把 `scope` 也改为 `public`，就能引用公开的维护说明。

### [有公开答案，为什么旧回复不能发？](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh&reader=public&context=public&check=1#scope)

```sh
python3 skills/scope-before-search/scripts/scope.py skills/scope-before-search/examples/public.json \
  --check skills/scope-before-search/examples/saved.json
```

这个例子会输出 `{"reuse":false,"decision":"answer"}`，退出码为 1。客户可以看到维护说明，旧回复却写的是内部转单流程。把 `public.json` 换成 `demo.json` 再跑一次，原文和来源编号都对得上，`reuse` 变为 `true`，退出码为 0。

请在可信环境中用最新资料和授权复核。脚本只返回复用判断和当前处理方式，不输出两份正文或编号。退出码 1 时丢弃旧答，需要新答时去掉 `--check` 和对应文件再查。退出码 2 时先检查输入。这项检查只覆盖原始检索结果，不判断改写稿或整段对话。

## 核对会议责任人

去掉第二条 Python 命令的 `--check` 及其参数，查看[发言时间线](skills/meeting-ownership/examples/demo.json)。[Skill](skills/meeting-ownership/SKILL.md) 每次只追一件事。脚本能标出可能相关的措辞，检查引用里是否出现发言人和期限。拒绝接手时也可能说出日期，仍需读原话。

> **m4 · Mina**　我来接手。我会在周五更新春季演示稿并发给客户。
>
> **m5 · Mina**　改一下，我周一发，周五不发了。

以上为译文。只引第 5 句会丢掉任务，只引第 4 句会留下过时的日期。[查看最后的判断](skills/meeting-ownership/examples/proposed.json)。两个脚本都不会派单或发消息。

### [周五出现了两次，能写进纪要吗？](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh#deadline)

```sh
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/demo.json \
  --check skills/meeting-ownership/examples/stale-due.json --fail-on-caution
```

**预期退出码为 3。** 两句引文都是真的。`due_replaced` 指向 m5，Mina 在这里把周五改到了周一。换成 `other-due.json`，脚本会标出 m2，草稿引用的两句话里只有 Jo 提到了周四。换成 `proposed.json`，周一这份草稿通过检查，退出码为 0。

[如果 Mina 只说“截止日改到周一”呢？](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh#revision) 把命令里的 `demo.json` 换成 `revised.json`。即使她没再提周五，1.2.1 也会标出 m5，提醒你复核。原稿保持不变。

### [谁答应周五发纪要？](https://shizhen-yi.github.io/shizhen-yi/before-you-act/?lang=zh#caution)

> **q1 · Mina**　Jo 说过，“我周五发会议纪要。”
>
> **q2 · Mina**　这件事我接不了。

这是两句英文原话的译文。[纪要草稿](skills/meeting-ownership/examples/misassigned.json)把周五发纪要的任务派给了 Mina。她的名字和日期都找得到，她本人答应了吗？

```sh
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/reported.json \
  --check skills/meeting-ownership/examples/misassigned.json --fail-on-caution
```

**预期退出码为 3。** `ok: true` 只说明格式和引用位置通过检查。第一句是转述，第二句是拒绝。负责人应留空，找 Jo 本人确认。加上 `--fail-on-caution`，脚本遇到疑似转述、附带条件、提名、能力描述或遗漏撤回等提醒时会停下。不加这个参数，结构检查通过就返回 0。有没有提醒都要核对原话。

### 引用没错，承诺还算数吗？

> **b1 · Sam**　我会在周五发简报。
>
> **b2 · Sam**　交接安排变了。我不再发简报。
>
> **b3 · Jo**　周五我可以帮忙。

[纪要草稿](skills/meeting-ownership/examples/first-only.json)只引用了 b1。用[三句英文原话](skills/meeting-ownership/examples/changed.json)检查它。

```sh
python3 skills/meeting-ownership/scripts/owner.py skills/meeting-ownership/examples/changed.json \
  --check skills/meeting-ownership/examples/first-only.json --fail-on-caution
```

预期退出码为 **3**，`uncited_withdrawal` 指向漏引的 b2。Sam 已经退出，Jo 只说可以帮忙。负责人先留空，等有人明确接手。

## 本地复核

原始盲测使用两个 Skill 的 1.0.0 版。检索 1.1.0 的[旧答复核](tests/test_reuse.py)单独测试。会议 1.1.1 的提醒另有[回归测试](tests/test_cautions.py)。 1.2.0 和 1.2.1 新增[期限检查用例](tests/test_deadlines.py)。

同一模型，有无 Skill 两组在新一套盲测中都答对了 **24/24**。第一套存在参考答案错误，两组原始分均为 **17/24**。没有测出准确率优势。两套题合计，受限记录进入模型输入的数量从 10 条降到 0 条。另一个反例也值得看，提名别人的人可能通过脚本的引用检查。[查看逐题证据和局限](eval/RESULTS.md)

```sh
python3 -m unittest discover -s tests
python3 tools/examples.py
python3 tools/replay.py
python3 tools/boundaries.py
```

[输入输出格式](eval/task.md) · [评分规则](eval/protocol.md) · [MIT 许可](LICENSE)
