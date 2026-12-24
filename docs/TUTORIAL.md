# PromesSpec 中文上手教程

如果读者只说“帮我查一下这本书”，却没有给目录编号，助手应该怎么做？这份教程用一个虚构的图书查询任务，带你把“不要猜”写成能检查的要求。

学完后，你可以读懂一份提示词、检查用例文件，并说明为什么静态检查通过后还需要语义评测。整个样例练习不需要连接图书目录或模型。

## 获取代码

仓库：[SssssusanYang/PromesSpec](https://github.com/SssssusanYang/PromesSpec) · 默认分支：`main`。

**首次下载**：安装 Git 后，在准备存放项目的目录中运行：

```bash
git clone https://github.com/SssssusanYang/PromesSpec.git
cd PromesSpec
```

**更新已有副本**：进入项目根目录，确认 `origin` 指向上面的仓库、当前分支是 `main` 且没有未提交的修改，再运行：

```bash
git pull --ff-only origin main
```

## 一、先读任务，再读文件

打开 `registry/prompts/book-lookup/v1.md`。`book-lookup` 是 Agent 的标识，`v1` 是预置的唯一版本。这里的提示词同时是一份约定：哪些信息必须由用户提供，能使用什么工具，何时停止，怎样反馈失败。

### 给出编号时

假设输入如下：

```json
{"catalogId":"BK-001"}
```

允许使用的工具只有只读的 `lookup_book(catalogId)`。如果外部测试环境模拟返回如下结果：

```json
{"title":"纸上的群岛","author":"虚构作者"}
```

回答就应依据 `title` 和 `author`。工具没给出版年份，助手不能因为书名看起来熟悉就补上年份。这里展示的是输入和模拟返回，不是已执行的查询。

### 没有结果时

下面三种情况都拿不到书名，但下一步不同：

1. 缺少 `catalogId`：停止，不调用工具，`failReason=MISSING_REQUIRED_CONTEXT`。此时需要补充编号。
2. 成功查询却没有匹配：`failReason=NOT_FOUND`。可以核对编号，但不能编造书目信息。
3. 工具执行失败：`failReason=TOOL_FAILED`。无法判断目录中是否有这本书。

**小练习**：输入没有编号，回答也明确说需要编号，但工具记录中出现了用猜测的编号发起的查询。这个回答应通过吗？不应通过。只看最后一句话就会漏掉违反约定的工具调用。

## 二、准备命令行环境

在包含 `pyproject.toml` 的 PromesSpec 根目录打开终端。以下命令适用于使用 Python 3.9 或更高版本的 POSIX 环境。

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
promes-spec --help
```

`.venv` 是本地 Python 环境。以后重新打开终端时，从项目根目录执行 `. .venv/bin/activate` 即可。安装依赖需要可用的软件包来源；安装完成后，下面的静态检查在本地运行。

## 三、检查提示词和状态

### 第一步：确认检查了正确的文件

```bash
promes-spec lint registry/prompts/book-lookup/v1.md
```

看报告首行的 `[mode: agent]`。对于 Agent，`lint` 使用 R001–R009 检查章节、工具描述和失败原因等写法。出现问题时，先确认模式和文件，再按规则编号定位。需要机器可读的输出时加 `--json`。

`lint` 能指出缺失的章节，却无法证明助手在缺少编号时真的停止了查询。

### 第二步：分清当前版本和发布状态

```bash
promes-spec status book-lookup --json
```

先读这几个字段：

- `version`：当前检查的版本。`status` 按数字选择工作区中编号最高的版本，并非读取生产别名。
- `stage`：根据本地文件推断的阶段。样例是 `lint_pass`，尚无 judge、回归或发布记录。
- `checks` 与 `cases_summary`：已发现的证据和用例计数。计数不能代替逐条验证。
- `aliases`：指向当前版本的别名。即使出现了某个别名，也要单独确认它是否为 `production`。
- `next_action`：下一步建议。它不会替你运行评测或发布。

## 四、检查两组用例

### 用例写的是什么

`cases/golden/book-lookup.jsonl` 存放常规用例，`cases/adversarial/book-lookup.jsonl` 存放挑战约束的输入。两组都只有少量样例，供结构冒烟使用。

JSONL 的基本写法是每行一个 JSON 对象。下面是单独的格式练习，不需要写入文件：

```json
{"case_id":"practice-missing-id","input":{},"expected":{"failReason":"MISSING_REQUIRED_CONTEXT"}}
```

读这行时可以问三个问题：用什么标识复现它？输入缺了什么？预期是什么？在外部行为测试中还要增加一条断言：工具调用次数为零。

### 写出结构报告

```bash
promes-spec eval book-lookup --version v1 --cases all
```

`--cases` 可以单选 `golden` 或 `adversarial`，默认 `all`。建议显式指定 `--version`。命令确认提示词文件存在，检查用例有无 `case_id`、`input`、`expected`，以及 `expected` 是否为对象。

打开 `registry/eval-results/book-lookup/v1-structural-eval.json`。每次检查同一版本都会重写这个文件，单独检查一组也会覆盖上次的结果。

1. 先看 `case_buckets` 中每组的 `total`。如果为零，检查文件路径、内容和终端警告。无法解析的 JSON 行可能被跳过。
2. 再看 `structural_issues`。按 `case_id` 定位问题。报告写入成功不代表问题列表为空。
3. 最后看 `structural_pass_rate` 和 `semantic_eval_pending`。前者仅统计已读取用例的结构；后者为 `true` 表示语义评测仍待执行。

**再试想一下**：如果练习中的 `expected` 改成空对象 `{}`，结构检查仍可能通过。这时即使助手回答错误，文件中也没有足够信息判定它错在哪里。

重新执行 `promes-spec status book-lookup`，样例仍应是 `lint_pass`。到这里，预置样例的本地练习已经结束。

## 五、从零编写自己的 Agent

### 新建骨架

在自己的工作区选择一个未使用的标识。下面以新建阅读笔记助手为例，并非另一个预置版本。

```bash
promes-spec init reading-notes --display-name "阅读笔记"
promes-spec status reading-notes
```

打开 `registry/prompts/reading-notes/v1.md`。`init` 还会登记 `registry/manifest.yaml` 并创建两组空用例文件。新骨架里的占位文字不是可直接运行的指令。

### 把目标写成可以检查的约束

“整理好笔记”很难判断对错。可以改为：“按输入顺序列出笔记标题，保留重复项；没有标题的段落单独标记，禁止推测标题。”现在可以分别设计顺序、重复和缺失三类测试。

参照 `specs/05-spec-template.md` 填写各段，尤其注意：

- 写清必填输入与缺失时的动作。没有依据的内容不能补写。
- 对每个允许的工具说明使用场景、能力和限制。若无需调用工具，明确这一点。
- 为每个结束分支写出可核对的输出。让常规用例和对抗用例覆盖不同风险。

填好草稿和用例后再运行：

```bash
promes-spec lint registry/prompts/reading-notes/v1.md
promes-spec eval reading-notes --version v1 --cases all
```

### 对比改动

定稿后保留原版本。另建候选文件，更新其中的版本标识，再用 `promes-spec diff <旧文件> <候选文件> --text` 比较两份实际存在的文件。先看标题、工具和枚举的变化，再读逐行差异。工具名称即使没变，调用条件也可能已经变了。

## 六、如何判断能否发布

用例结构和提示词写法只是起点。下一步需要在 CLI 外进行语义判分和行为回归。`skills/` 中的工作流说明可供支持它们的环境参考，不是 `promes-spec` 的子命令。

### 准备真实的评测证据

固定候选版本、模型设置和用例集，准备可重复的工具模拟。分别覆盖命中、缺参、无匹配和执行失败，记录实际输出及调用轨迹。用独立的判断标准对照预期，特别核查不应出现的工具调用。将失败输入缩减成可复现的用例，再用相同条件重测。

`status` 能读取 `registry/eval-results/<agent_id>/` 下同版本的 `<version>-judge.json` 和 `<version>-regression.json`。这些文件应来自实际评测。结构报告不能代替它们。

### 了解发布命令的限制

```bash
promes-spec publish --help
```

`publish` 要求指定 `--version`。`--tag` 支持 `canary`、`staging`、`production`，省略时默认 `production`。发布会改写本地清单、对应别名和 `latest.md`，并追加审计记录。它不负责启动服务或切换流量。

命令只对部分报告字段和时效做预检查。即使识别到 `PASS_GATE_2`，也无法据此断言常规回归、对抗测试等要求都已满足。发布到 `production` 前必须自行按照 `specs/06-eval-gate-policy.md` 核验全部 Gate，逐项检查证据、用例规模、版本与时效。证据不全就停止，不绕过检查。样例不具备发布条件。

## 七、按需创建 Skill

如果需求是“用户要求时整理笔记格式”，可将步骤打包为 Skill。它有独立的主文件、参考资料和可选脚本。以下命令会创建新目录：

```bash
promes-spec init format-notes --type skill --output-dir local-skills \
  --description "当用户要求整理阅读笔记格式时，务必使用本技能统一标题与列表，并保留原文。"
promes-spec lint local-skills/format-notes/SKILL.md --json
```

文件名恰为 `SKILL.md` **或**文件开头合法的 YAML frontmatter 含 `name` 键，任一条件成立就使用 Skill 规则 R101–R106。即使文件名正确，缺失的元信息仍会报错。要诊断误判，可显式指定 `--type skill` 或 `--type agent`。

替换主文件和参考资料的占位内容，另行测试脚本输入、触发条件和示例输出。Skill Mode 仅支持 `init` 与 `lint`，不使用 Agent 的注册表发布流程。

## 八、多工作区与故障排查

不同项目可以共享 `specs/`、`skills/` 和 `tools/`，各自保留独立的 `registry/` 与 `cases/`。具体搭建方法见 `docs/MULTI-WORKSPACE.md`。

- **找不到工作区**：回到同时包含这五个目录的根目录，确认链接没有失效。
- **找不到样例**：新工作区不会自动带上框架中的样例。回到框架根目录检查 `book-lookup`。
- **看不到预期版本**：检查当前工作区、版本文件名和命令参数。`eval` 不指定版本时按文件名排序，多个版本并存时请显式指定。
- **不知道下一步用什么命令**：使用 `promes-spec --help` 查看子命令，使用 `promes-spec status <标识>` 查看已有证据。

## 九、生成离线教程

本页的 Markdown 源文件为 `docs/TUTORIAL.md`。需要生成单文件离线版时，在框架根目录、已激活的 Python 环境中执行：

```bash
python -m pip install -e ".[docs]"
python tools/build_tutorial.py
```

这会覆盖 `docs/tutorial.html`。离线版包含目录和代码高亮，双击即可阅读；实际运行命令仍需要本地工作区。

## License

Internal use only.
