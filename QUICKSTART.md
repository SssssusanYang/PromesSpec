# PromesSpec 快速开始

先检查随附的虚构样例，再按需创建自己的 Agent 或 Skill。完成样例练习不需要模型、真实图书目录或发布权限。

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

## 1. 安装 CLI

在项目根目录运行，使用 Python 3.9+。如果已经安装并激活了环境，可直接查看帮助。

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
promes-spec --help
```

## 2. 查看已有版本

```bash
promes-spec lint registry/prompts/book-lookup/v1.md
promes-spec status book-lookup --json
```

打开 [v1 提示词](registry/prompts/book-lookup/v1.md)，对照 `lint` 的模式和提示。`status` 中应看到 `agent_id` 为 `book-lookup`、`version` 为 `v1`、`stage` 为 `lint_pass`。这是唯一预置版本，没有 judge、回归报告或发布记录，不要重复初始化。

确认自己能从提示词中找出四种预期行为：

1. 有 `catalogId` 时，只能用只读工具 `lookup_book(catalogId)` 查询；命中后使用返回的 `title` 和 `author`。
2. 缺少 `catalogId` 时，不调用工具，返回 `failReason=MISSING_REQUIRED_CONTEXT`。
3. 查询完成但无匹配时，返回 `failReason=NOT_FOUND`。
4. 查询工具执行失败时，返回 `failReason=TOOL_FAILED`，不能把失败当作无匹配。

## 3. 检查用例结构

```bash
promes-spec eval book-lookup --version v1 --cases all
promes-spec status book-lookup
```

`--cases` 可选 `golden`、`adversarial` 或 `all`（默认）。这次读取：

- `cases/golden/book-lookup.jsonl`
- `cases/adversarial/book-lookup.jsonl`

报告写入 `registry/eval-results/book-lookup/v1-structural-eval.json`。同版本再次执行会覆盖该文件。逐组查看 `total`、`structural_issues` 和 `semantic_eval_pending`。每条用例应是单行 JSON 对象，包含 `case_id`、`input` 和对象类型的 `expected`。还要留意格式错误被跳过的警告以及空用例组。

这些少量用例仅做结构冒烟。命令成功写出报告，不等于所有用例都有效，更不代表模型按要求调用了工具。`stage` 仍应是 `lint_pass`。到这里样例练习就完成了。

## 4. 可选：新建 Agent

以下命令会写入当前工作区。请在自己的[独立工作区](docs/MULTI-WORKSPACE.md)中使用尚未占用的名字。

```bash
promes-spec init reading-notes --display-name "阅读笔记"
promes-spec status reading-notes
```

`init` 会创建 `registry/prompts/reading-notes/v1.md`，补齐两组空用例文件，并在 `registry/manifest.yaml` 登记。对照 [Agent 模板](specs/05-spec-template.md)填完占位内容，补充正常输入、边界情况和对抗用例，再检查：

```bash
promes-spec lint registry/prompts/reading-notes/v1.md --json
promes-spec eval reading-notes --version v1 --cases all
```

定稿后如需迭代，保留原版本，另建新版本。等两份文件都存在，再用 `promes-spec diff <旧文件> <新文件> --text` 核对差异。

## 5. 可选：创建 Skill

```bash
promes-spec init format-notes --type skill --output-dir local-skills \
  --description "当用户要求整理阅读笔记格式时，务必使用本技能统一标题与列表，并保留原文。"
promes-spec lint local-skills/format-notes/SKILL.md --json
```

`lint` 以文件名 `SKILL.md` **或**合法 YAML frontmatter 中的 `name` 键为识别条件。需要排查时可指定 `--type skill` 或 `--type agent`。Skill Mode 支持创建和静态检查，脚本与实际触发效果要另行验证。详见 [Skill Mode 指南](docs/CHANGE-2026-07-03-skill-mode.md)。

## 6. 了解发布前还缺什么

语义判分和回归必须由外部评测流程执行。使用足量用例，检查实际输出与调用轨迹，保留与候选版本匹配、仍在有效期内的证据。发布前可用 `promes-spec publish --help` 查看参数。

`publish` 要求 `--version`，`--tag` 可选 `canary`、`staging` 或 `production`，省略时默认 `production`。所有标签都会修改本地注册表及 `latest.md`。发布到 `production` 前要自行核验[全部 Gate](specs/06-eval-gate-policy.md)，不能仅依赖 CLI 预检查或 `status` 的建议。缺少证据时停止，回退版本也要遵守同样的检查。

更多练习见[中文上手教程](docs/TUTORIAL.md)。

## License

Internal use only.
