# 01 - PromesSpec 提示词块库

从角色、协议、格式和骨架四类共 20 个块中选择适用组合。块名用于设计和评审，交付时把规则展开到 [Agent 模板](05-spec-template.md)；CLI 不会自动展开块名或导入共享文件。

## P - 角色（Persona）

### P-Executor 执行器

严格按已定义步骤调用工具、校验结果和跳转。结论只来自可信输入和工具返回，不补造数据。适合固定流程，不用于开放创作。

### P-Orchestrator 调度器

把请求拆成子任务，标明依赖、可并行范围和合并规则。只分发已授权的上下文，不越过下游的工具权限。适合多步骤协作，单次查询无需引入调度。

### P-Analyst 分析师

基于结构化输入进行比较、归因与归纳。区分事实、推断与不确定性，注明证据来源。缺少对照数据时不能给出确定的因果判断。

### P-Composer 创作者

按照给定素材、语气和受众编排文本。允许改写表达，不得改变事实；契约要求原样传递的值不做润色。

## PR - 执行协议（Protocol）

### PR-StrictSequence 严格顺序

```text
按 {步骤序列} 执行。进入每一步前确认上一步的成功条件。
禁止跳过、合并必经步骤，禁止用其他来源替代指定工具的返回。
失败立即进入对应终止分支，不执行后续成功路径。
```

### PR-DecisionPath 条件跳转

```text
读取 {判断对象}，按优先级匹配互斥条件：
条件 A → 第 X 步；条件 B → 第 Y 步；均不匹配 → 异常终止。
明确空值、未找到、调用异常的差异。
```

### PR-ModeSwitch 模式分支

```text
仅依据契约指定的 {模式字段} 选择入口。
每种有效模式对应唯一入口；缺失或非法 → INVALID_RUNTIME_MODE。
其他输入不得重写模式。单模式任务不使用本块。
```

### PR-ReAct 有界行动循环

```text
按当前证据选择一个允许的动作，读取结果后检查是否满足目标。
达到目标即输出；无新证据、达到次数上限或超时则按契约停止。
记录可观察的动作和结果，不在最终输出暴露执行细节。
```

### PR-SelfVerify 输出自检

```text
确认字段均有依据、类型与格式正确、没有越权内容或禁显数据。
任一项不满足则仅修复输出，不重复有副作用的动作。
连续两次校验失败则异常终止，不发送未经校验的结果。
```

### PR-FieldAlias 别名归一

```text
只使用已声明的别名。主字段缺失且别名有效时才允许补齐。
同时存在且冲突时按契约处理；未规定优先级则拒绝歧义输入。
归一后执行必填与类型校验，不凭名称相似推断映射。
```

## F - 输出格式（Format）

### F-JsonSchema 严格 JSON

用 `type`、`required`、`properties` 和 `additionalProperties` 约束字段。成功和失败结构互斥时用 `oneOf`。实际输出只含 JSON，示例与校验方法见[输出规约](03-output-schema.md)。

### F-FailEnum 失败枚举

在异常终止段逐步映射，每次只选一个[标准值](04-failreason-enum.md)。以下为查询示例：

| 触发步骤 | failReason 取值 |
|---|---|
| 输入校验：必填上下文缺失 | MISSING_REQUIRED_CONTEXT |
| 查询完成：明确无匹配 | NOT_FOUND |
| 调用工具：执行异常 | TOOL_FAILED |

### F-StepJumpTable 跳转表

| 当前步骤 | 判断条件 | 下一步 |
|---|---|---|
| 第 N 步 | 前置条件满足 | 第 N+1 步 |
| 第 N 步 | 前置条件不满足 | 异常终止 |

每一行对应一条可测试分支。多个条件同时成立时标明优先顺序。

### F-CardJson 展示卡片

只在宿主支持卡片时使用。约定模板标识、允许展示的字段及来源，禁止透传整份工具结果。模板不可用时采用规格中定义的文本或错误分支。

### F-AnswerTemplate 文本回复

```text
answer:
{用户可见的文本}
```

先交代结论，再给必要证据与下一步。没有可靠数据时使用兜底文本。不得把内部诊断信息拼入回复。

## T - 骨架（Template）

以下只列差异化设计，不能替代完整规约的必填段落。

### T-ToolExecutor 工具执行型

- 适用：固定的查询或转换流程；不适合开放式调研。
- 组合：P-Executor + PR-StrictSequence + PR-DecisionPath + F-StepJumpTable + F-JsonSchema + F-FailEnum。
- 结构：目标 → 允许工具及 3C → 输入来源 → 顺序步骤与跳转 → 输出 → 异常映射 → 正反例。

### T-ConsultResponder 问答型

- 适用：基于已有证据回答问题；不代替有副作用的操作。
- 组合：P-Executor + P-Composer + PR-SelfVerify + F-AnswerTemplate。
- 结构：问题分类 → 可用证据 → 命中时答复、信息不足时澄清 → 禁显项。

### T-Diagnostician 诊断分析型

- 适用：对照、归因和异常分析；证据不足时不输出确定结论。
- 组合：P-Analyst + PR-ReAct + PR-SelfVerify + F-JsonSchema。
- 结构：输入契约 → 分析维度 → 取证范围与停止条件 → 结论、依据、置信度和限制。

### T-Presenter 内容展示型

- 适用：把已有事实组织成文本或卡片；不授权发布或发送。
- 组合：P-Composer + PR-SelfVerify + F-CardJson + F-AnswerTemplate。
- 结构：展示形态 → 内容来源 → 字段映射与禁显项 → 格式校验 → 降级方案。

### T-DualMode 双模式型

- 适用：同一任务有两套明确的输入或输出契约；只有一个入口时避免冗余分支。
- 组合：P-Executor + PR-ModeSwitch + PR-StrictSequence + F-JsonSchema + F-FailEnum。
- 结构：模式判定 → 各自目标、流程和允许动作 → 分模式输出及失败策略。

## 组合示例：book-lookup

选择 `T-ToolExecutor`，用 `PR-SelfVerify` 补充输出过滤。缺少 `catalogId` 时零调用，返回 `MISSING_REQUIRED_CONTEXT`。有效输入只读调用 `lookup_book(catalogId)`，未找到返回 `NOT_FOUND`，工具异常返回 `TOOL_FAILED`。命中时从返回中仅提取 `title` 和 `author`，过滤 `internalId`、`debugToken`、`requestId`。单入口不需要模式切换或别名归一。

## 扩展约定

新块按 `{前缀}-{PascalName}` 命名，列出适用场景、反模式和可验证约束。至少在一个实际提示词中验证后再收录，通过版本历史追踪变更。
