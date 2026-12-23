# Registry - PromesSpec 提示词制品仓库

> 本目录存放 Agent 提示词、环境别名、评测结果与审计日志。初始只登记了虚构的 [book-lookup](prompts/book-lookup/v1.md)：`latest_version` 为空，尚无发布或评测记录。下文的版本和别名仅说明格式。

---

## 目录结构

```text
registry/
├── manifest.yaml          # 全局清单：agent_id -> versions / latest_version
├── aliases.yaml           # 环境别名：production / staging / canary
├── audit.log              # 审计日志（追加写）
├── prompts/
│   └── {agent_id}/
│       ├── v1.md           # 不可变历史
│       ├── v2.md           # 不可变历史
│       └── latest.md       # 最近一次发布的副本，不代表 production
└── eval-results/
    └── {agent_id}/
        ├── v1-structural-eval.json
        ├── v1-judge.json
        ├── v1-regression.json
        ├── v2-judge.json
        └── v2-regression.json
```

---

## manifest.yaml schema

```yaml
schema_version: 1
agents:
  {agent_id}:
    owner: <team or person>
    created_at: <ISO8601>
    latest_version: v{N}
    versions:
      - version: v1
        published_at: <ISO8601>
        publisher: <user>
        overall_score: 0.86
        gate_decision: PASS
      - version: v2
        published_at: <ISO8601>
        publisher: <user>
        overall_score: 0.91
        gate_decision: PASS
```

---

## aliases.yaml schema

```yaml
schema_version: 1
aliases:
  {agent_id}:
    production: v2
    staging: v2
    canary: v1
```

---

## audit.log 格式

每行一条记录，制表符分隔：

```text
{iso8601}\t{action}\t{agent_id}\t{version}\t{extra}
```

`action` 取值：`PUBLISH` / `FORCE_PUBLISH`。只记录必要的变更原因，勿填写隐私数据或凭据。

---

## 不可变性约束

1. `prompts/{agent_id}/v{N}.md` 骨架填完并定稿后禁止修改（参见 [AGENTS.md](../AGENTS.md)）
2. 任何变更产生新 `v{N+1}.md`
3. `latest.md` 由 `promes-spec publish` 自动覆写，开发者不要手动改
4. `audit.log` 只追加，禁止删除/修改历史行
5. `eval-results/` 按版本号命名。重复运行结构检查会覆盖该版本的结构报告，需长期保留的证据请独立归档。

---

## 与 CLI 命令的关系

| 命令 | 修改的文件 |
|------|-----------|
| `promes-spec init` | 创建 `prompts/{agent_id}/v1.md` + manifest 注册 |
| `promes-spec lint` | 只读 |
| `promes-spec diff` | 只读 |
| `promes-spec eval` | 写 `eval-results/{agent_id}/v{N}-structural-eval.json` |
| `promes-spec publish` | 更新 manifest + aliases + latest.md + audit.log |
