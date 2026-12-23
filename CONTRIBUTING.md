# PromesSpec 协作指南

适用于获授权的内部协作。先读[项目约定](AGENTS.md)和[快速开始](QUICKSTART.md)。新任务建议使用[独立工作区](docs/MULTI-WORKSPACE.md)，避免把本地数据写入共享样例。

## 准备本地环境

在项目根目录用 Python 3.9+ 创建开发环境：

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,docs]"
python -m pytest tools/tests
promes-spec lint registry/prompts/book-lookup/v1.md
promes-spec status book-lookup --json
```

上述测试和静态检查不执行语义评测。随附的 `book-lookup` 只有 `v1`，阶段为 `lint_pass`，没有 judge、回归或发布记录。

## 按修改类型准备验证

### Agent 与用例

- 在 [Agent 模板](specs/05-spec-template.md)中明确目标、必填输入、停止条件和输出约定。按[工具描述规范](specs/02-3c-tool-template.md)写清适用场景、能力和限制。每个失败分支映射到一个[失败原因](specs/04-failreason-enum.md)。
- 保留已定稿版本。迭代时另建版本文件，同步文件名与版本元信息。用 `promes-spec diff <旧文件> <新文件> --text` 检视变更。
- 在 `cases/golden/` 和 `cases/adversarial/` 下补充同名 JSONL 文件。每行一个对象，包含唯一的 `case_id`、`input` 和对象类型的 `expected`。除了期望的回答，还要说明何时不应调用工具。
- 使用虚构数据。不要把个人信息、本机绝对路径、访问凭据、原始日志或可定位真实系统的地址写入提示词、用例与报告。分享检查结果前，留意输出中的文件路径。

### Skill 与规则

- 验证文件名为 `SKILL.md` **或**合法 YAML frontmatter 含 `name` 键时均进入 Skill Mode；两项都没有时进入 Agent 模式。覆盖显式 `--type` 指定的情况。
- 用 `lint --json` 检查识别原因、规则编号和严重级别。修改规则时补充命中、未命中和边界测试，说明是否影响现有文件。脚本行为应另行测试。
- 规则、模板和实现的含义要一致。参阅 [Skill Mode 指南](docs/CHANGE-2026-07-03-skill-mode.md)。

### CLI 与文档

修改 CLI 时，在 `tools/tests/` 中用临时工作区验证返回码、错误提示和写入范围，避免测试修改示例注册表。文档中的选项以对应命令的 `--help` 和实现为准，注明会写入文件的步骤。

[教程源文件](docs/TUTORIAL.md)使用 Markdown。保留清楚且不重复的二、三级标题，便于生成目录。修改教程后，在已安装 `docs` 依赖的环境运行 `python tools/build_tutorial.py`，检查 `docs/tutorial.html` 并与源文件一起提交。

GitHub Pages 从 `main` 的 `/docs` 发布。Jekyll 使用 `docs/index.html` 引入生成的 `tutorial.html`。推送到 `main` 后自动部署，无需另改首页；仅更新 Markdown 不会重新生成 HTML。

## 评审与发布

说明变更目的、影响的文件和实际运行过的验证。列出尚未验证的行为，不要把计划或示例写成已通过的结果。

1. `lint` 检查提示词；`eval` 只检查用例结构。核实每组用例数量、跳过警告、结构问题与覆盖范围。少量样例只能用作冒烟检查。
2. 在 CLI 外执行语义判分、常规回归和对抗测试，检查同版本报告、实际工具调用及失败分支。`status` 仅读取已有证据并提供建议。
3. 发布到 `production` 前，自行逐项核验[全部 Gate](specs/06-eval-gate-policy.md)。`publish` 的预检查不等于完整核验。证据缺失、过期或结论不明确时停止，补齐验证后再评审，不绕过门槛。

## License

Internal use only.
