# 示例：只读书目查询

[`book-lookup/v1.md`](../registry/prompts/book-lookup/v1.md) 是根据 [Agent 模板](../specs/05-spec-template.md) 写成的虚构示例。无需接入真实的图书系统。

在项目根目录运行：

```bash
promes-spec lint registry/prompts/book-lookup/v1.md
promes-spec status book-lookup --json
promes-spec eval book-lookup --version v1 --cases all
```

- [两条正向用例](../cases/golden/book-lookup.jsonl)检查查询参数和允许公开的返回字段。
- [五条对抗用例](../cases/adversarial/book-lookup.jsonl)覆盖缺参、未命中、工具异常、空编号和不完整返回。

外部回归时仅将 `input` 提供给被测模型。`fixture` 用来模拟只读工具：对象表示命中，`not_found` 表示未找到，`exception` 表示调用失败。`expected` 仅供评分器对照实际调用次数、参数和最终输出。缺参和空编号用例不得调用工具。

CLI 的 `eval` 只验证 JSONL 结构，不模拟工具或评判模型。示例数量低于[正式门槛](../specs/06-eval-gate-policy.md)，因此不附带判分、回归结论或发布别名。
