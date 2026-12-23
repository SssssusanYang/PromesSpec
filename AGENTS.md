# AGENTS.md - PromesSpec 项目级 AI 行为指南

本文件为 Cursor / Claude / Copilot 等 AI 编程助手在本仓库工作时的行为规范。

---

## 核心约束

1. **Spec 是事实源**：任何 prompt 改动必须先改 `specs/`，再改 prompt 内容，最后跑 `promes-spec lint` 和 `eval`。
2. **禁止跳过 eval-gate**：未通过 [`specs/06-eval-gate-policy.md`](specs/06-eval-gate-policy.md) 的 prompt 禁止合并到 `latest.md`。
3. **不可变历史**：`init` 创建的骨架可以填写。`registry/prompts/{agent_id}/v{N}.md` 定稿送评后不允许修改，迭代必须新增 `v{N+1}.md`。
4. **工具描述必须 3C 化**：所有 prompt 中的工具定义必须遵循 [`specs/02-3c-tool-template.md`](specs/02-3c-tool-template.md)。
5. **失败原因必须枚举化**：所有 prompt 中的 `failReason` 必须遵循 [`specs/04-failreason-enum.md`](specs/04-failreason-enum.md)，禁止用 "X 或 Y 或 Z" 这种字符串拼接。

---

## 工作流（指向单一真理源）

工作流的具体步骤**不在本文件维护** —— 真理源是状态机：

- 代码：[`tools/promes_spec/status.py`](tools/promes_spec/status.py)（8 阶段：`empty → has_spec → has_draft → lint_pass → has_judge → judge_pass → regression_pass → published`）
- 文档：[`skills/lifecycle.mdc`](skills/lifecycle.mdc)（导航员 skill，负责读状态 / 推下一步 / 可选编排）

任何时候不知道下一步该做什么：

| 你是 | 这样查 |
|------|--------|
| Cursor 用户 | 召唤 `/lifecycle` skill |
| 其他 AI 助手（Claude / Codex / Copilot 等） | 跑 `.venv/bin/promes-spec status <agent_id>`，读 `next_action.skill` 字段 |
| 命令行用户 | 同上，或加 `--json` 拿机器可读输出 |

三条路径共用 `compute_status()`。状态建议不替代发布前核验。外部 Skill 资产采用 [`specs/07-skill-mode-rules.md`](specs/07-skill-mode-rules.md)，只使用 `init --type skill` 和 `lint`，不进入 Agent 发布流程。

---

## 文件命名约定

- spec 文件：`specs/{NN}-{kebab-name}.md`，NN 为两位数字前缀
- skill 文件：`skills/{kebab-name}.mdc`
- prompt 版本文件：`registry/prompts/{agent_id}/v{N}.md`，N 从 1 开始
- 结构检查：`registry/eval-results/{agent_id}/v{N}-structural-eval.json`，不代表语义评测
- 外部语义评测：同目录 `v{N}-judge.json` 和 `v{N}-regression.json`
- case 文件：`cases/{golden|adversarial}/{agent_id}.jsonl`；失败样本归档到 `cases/bad-cases/{agent_id}/`

---

## DDD Bounded Context

本仓库严格按四个有界上下文组织，跨边界引用必须通过明确接口（spec / 文件路径）：

| Context | 目录 | 内部职责 | 对外契约 |
|---------|------|----------|----------|
| **Authoring** | `specs/` | 定义规约、模板、原则 | spec 文件被所有人引用 |
| **Engineering** | `skills/` | 生成/优化提示词的流程 | 输入输出 JSON Schema |
| **Evaluation** | `cases/` + `tools/promes_spec/eval.py` | 用例结构检查及外部评测衔接 | 评测报告 JSON |
| **Operations** | `registry/` + `tools/promes_spec/publish.py` | 管理 prompt 版本 + 发布 | manifest.yaml + aliases.yaml |

---

## 禁止事项

- 禁止直接修改 `registry/prompts/{agent_id}/v{N}.md` 中已定稿的版本
- 禁止在 `skills/*.mdc` 中硬编码业务上下文（应通过参数注入）
- 禁止绕过 `specs/06-eval-gate-policy.md` 的门槛阈值
- 禁止在 prompt 内容里使用 `// ... 等等` 这种省略号，必须完整声明
- 禁止单条 PR 同时改 spec + skill + prompt，应拆成独立 commit
