# PromesSpec

**[在线阅读中文上手教程](https://sssssusanyang.github.io/PromesSpec/)** · [快速开始](QUICKSTART.md)

PromesSpec 用本地文件管理 Agent 提示词、用例、评测报告和版本别名，也能创建和检查按需使用的 Skill。第一次使用可以从一个虚构的图书查询任务开始，看看静态检查能发现什么、哪些行为需要另行验证。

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

## 运行样例

在包含 `pyproject.toml` 的项目根目录执行。以下示例使用 Python 3.9 或更高版本和兼容 POSIX 的终端。

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
promes-spec lint registry/prompts/book-lookup/v1.md
promes-spec status book-lookup --json
promes-spec eval book-lookup --version v1 --cases all
```

唯一预置版本是 [`book-lookup` 的 v1](registry/prompts/book-lookup/v1.md)，无需初始化。它只允许使用只读工具 `lookup_book(catalogId)`，成功时依据工具返回的 `title` 和 `author` 作答。缺少 `catalogId` 时不调用工具，`failReason` 为 `MISSING_REQUIRED_CONTEXT`；未找到为 `NOT_FOUND`，工具失败为 `TOOL_FAILED`。

[常规用例](cases/golden/book-lookup.jsonl)和[对抗用例](cases/adversarial/book-lookup.jsonl)数量很少，仅用于结构冒烟检查。样例的 `status` 阶段为 `lint_pass`，没有 judge、回归或发布记录。`eval` 会写入结构报告，但不运行模型或工具，也不会把样例推进到下一阶段。

## 命令与边界

- `init` 默认创建新 Agent 的 `v1.md`、缺少的空用例文件并登记清单。`init --type skill` 创建独立的 Skill 目录。
- `lint` 检查文件。文件名恰为 `SKILL.md` **或**文件开头的合法 YAML frontmatter 含 `name` 键，就走 Skill 规则 R101–R106；其余走 Agent 规则 R001–R009。可用 `--type agent` 或 `--type skill` 指定模式。
- `diff` 对比两个已有文件的行数、标题、工具和枚举变化。加 `--text` 查看逐行差异。
- `status` 读取工作区，显示阶段、已有证据和下一步建议。`lint` 与 `status` 均支持 `--json`。
- `eval` 只检查用例结构，结果写入 `registry/eval-results/<agent_id>/<version>-structural-eval.json`。语义判分和行为回归需要在 CLI 外执行。
- `publish` 修改本地注册表，支持 `canary`、`staging` 和 `production`，默认是 `production`。每个标签都会更新 `latest.md`。命令的预检查不覆盖所有 Gate；发布到 `production` 前必须自行逐项核验[全部 Gate](specs/06-eval-gate-policy.md)，证据不足时停止，不得绕过检查。修改别名不会部署服务。

查看完整参数：`promes-spec --help` 或 `promes-spec <命令> --help`。Skill Mode 的专用能力限于 `init` 和 `lint`。

## 工作区与文档

共享的 [specs/](specs/) 定义写作和评测规则，[skills/](skills/) 提供可选的工作流说明，[tools/](tools/) 实现 CLI。各工作区分别管理自己的 [registry/](registry/) 和 [cases/](cases/)。工作流说明与待检查的 `SKILL.md` 是两类文件。

- [快速开始](QUICKSTART.md) · [中文上手教程](docs/TUTORIAL.md)
- [Skill Mode 指南](docs/CHANGE-2026-07-03-skill-mode.md) · [多工作区搭建](docs/MULTI-WORKSPACE.md)
- [协作指南](CONTRIBUTING.md) · [前端规划](docs/FRONTEND-PLAN.md) · [运行时规划](runtime/README.md)

## License

Internal use only.
