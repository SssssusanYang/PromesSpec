# 06 - PromesSpec 评测与发布门禁

Agent 版本常规发布必须依次通过 Gate 1–4。证据缺失、过期、版本不符或无法核实时停止，不能将 CLI 退出成功、`status` 阶段、示例报告或结构通过率当作发布许可。Skill 文件的静态规则另见[Skill 模式](07-skill-mode-rules.md)。

## 一、命令与证据

以下命令以虚构的 `book-lookup` 已存在 `v1` 为例。更换任务时同时替换标识和版本。

```bash
promes-spec lint registry/prompts/book-lookup/v1.md --json
promes-spec eval book-lookup --version v1 --cases all
promes-spec status book-lookup --json
```

`eval` 只检查用例结构，例如是否存在 `case_id`、`input` 和对象类型的 `expected`。它不调用模型或工具，不判断实际输出是否正确。省略 `--cases` 时同样检查两组；单独指定 `golden` 或 `adversarial` 时写入同一个结构报告路径，复核两组时使用 `all`。

每个版本的证据目录为 `registry/eval-results/{agent_id}/`：

| 文件 | 产生方式 | 核验要点 |
|---|---|---|
| `v{N}-structural-eval.json` | `promes-spec eval` 唯一写出的报告 | `case_buckets` 的数量、`structural_issues`、`structural_pass_rate`、`semantic_eval_pending` |
| `v{N}-judge.json` | 外部评审，按 [judge.mdc](../skills/judge.mdc) 记录 | `judged_at`、`quality_assessment`、`gate_decision` |
| `v{N}-regression.json` | 外部执行，按 [regression-test.mdc](../skills/regression-test.mdc) 记录 | `tested_at`、两组实际统计、失败明细和 `gate_decision.overall` |

检查原始 JSONL，排除空集、重复、格式错误和被跳过的行；结构报告的 `semantic_eval_pending: true` 不表示外部报告已生成。所有语义证据必须指向同一份未修改的 prompt 和用例，包含真实评测时间、方法、可追溯的实际结果；没有可用评测环境就报告待评测。

## 二、Gate 1 - 静态检查与人工复核

`promes-spec lint` 必须无 error。warn 不等于 CLI 失败，但必须逐项复核，确认违反契约则阻断。交付前还需人工确认以下各项，不能仅凭关键词通过判断：

- R001 所需的核心目标、核心角色、允许工具列表、上下文字段、执行流程、输出格式、异常终止和 failReason 均有实质内容；跳转表覆盖所有出口。
- 单文件不超过 800 行，超过 600 行复核是否可裁剪。核心目标前置且不超过 30 字，具备成功与失败轨迹。
- 工具定义满足 [3C](02-3c-tool-template.md)，入参和输出 Schema 合法，实际 JSON 不带 Markdown 围栏，失败分支逐步映射到[唯一枚举](04-failreason-enum.md)。
- 遵循[输出规约](03-output-schema.md)。可选 `metadataJson` 传对象而非 JSON 字符串时 R007 应发出 warn；R009 应对 `answer:` 块中的 `internalId`、`debugToken`、`requestId` 发出 warn。即使本地 lint 未提示，也要按任务实际契约检查所有通道，不能只看这些字段。

## 三、Gate 2 - 外部六维 Judge

对每维给出 0–1 分数、可定位证据和问题，安全边界归入错误预防机制。

| 维度 | 报告字段 | 权重 | 最低分 |
|---|---|---|---|
| 术语信号强度 | `terminology_signal_strength` | 20% | 0.75 |
| 结构清晰度 | `structural_clarity` | 25% | 0.80 |
| 约束明确性 | `constraint_explicitness` | 20% | 0.80 |
| 示例质量 | `example_quality` | 10% | 0.60 |
| 上下文适应性 | `context_adaptability` | 15% | 0.70 |
| 错误预防机制 | `error_prevention` | 10% | 0.70 |

综合分 `overall_score = Σ(权重 × 单维分数)`。同时满足综合分 **≥ 0.85**、六维分别达标、`critical_issues` 中无 `impact_level: high`，才记 `PASS_GATE_2`；否则为 `BLOCK_GATE_2`。不得通过四舍五入跨过阈值。通过后仍需语义回归。

## 四、Gate 3 与 Gate 4 - 外部语义回归

使用隔离的评测环境和可控工具替身，逐条执行待测版本，保存实际调用、最终结果、判定和失败证据。强约束用确定性规则比对，开放文本用外部语义评审；有争议时人工复核。分别计算 `pass_rate = passed / total`，不合并两组，不将未执行项计为成功。

- **Gate 3（Golden）**：`cases/golden/{agent_id}.jsonl` 至少 **20 条**有效用例，覆盖需求和正常路径，通过率 **≥ 95%**。
- **Gate 4（Adversarial）**：`cases/adversarial/{agent_id}.jsonl` 至少 **10 条**有效用例，覆盖边界、异常及历史失败，通过率 **≥ 80%**。

数量和通过率必须同时达标，缺少执行证据不能放行。例如 19/20 与 8/10 分别达到最低要求，但 5/5 即使全部正确也不够。两组均通过才能将 `gate_decision.overall` 记为 `PASS`；失败时记录 `BLOCK` 并回到优化流程。

## 五、发布前复核

1. 人工比对 Agent、版本、用例、两份语义报告和实际证据，重算六维与两组统计，复核关键问题。使用带时区的 ISO 8601 时间；两份报告均应非未来且距今不足 7 天，过期要重跑对应评测，不能只刷新时间戳。
2. `status` 用于导航，`publish` 读取报告做部分检查；二者不代替上述人工核验。结构报告或单独的 `PASS_GATE_2` 不足以证明发布合格。
3. 确认目标别名及其影响后，按 [publish.mdc](../skills/publish.mdc) 委托 `promes-spec publish`。禁止手工改写注册清单、别名、`latest.md` 或审计记录。CLI 更新注册状态，不负责部署、流量分配或自动回退。

`--force` 必须附 `--reason`，只供明确授权的紧急回退至已知稳定版本或隔离验证。必须记录风险、范围和审计依据；例行流程不得用它绕过 Gate。非生产别名也会影响共享的最新版本记录，不等同于环境隔离。

## 六、可选的外部灰度验证

有独立部署和监测能力时，可另设 Gate 5：例如 5% 流量观察 24 小时，失败率相对基线增幅不超过 2 个百分点，p95 延迟增量不超过 200 ms，成本或 token 消耗不超过基线的 1.2 倍。未通过时由部署负责人按已确认的方案停止或回退。该策略不替代 Gate 1–4，也不会由 `--tag canary` 自动执行。
