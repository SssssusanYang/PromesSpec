# 03 - 输出格式与 Schema 规约

为每个任务分别声明工具入参、原始工具结果、最终可见输出的契约。三者不等价。字段和输出通道由具体任务决定，下面的书目字段、文本前缀和卡片均不是全局必填项。

## 一、输出通道

- **结构化结果**：交给程序处理的纯 JSON，逐字段声明类型、来源、必填性与可见范围。
- **文本回复**：仅在使用文本模板时，单独一行 `answer:` 后写用户可见内容。
- **展示卡片**：仅在宿主支持时，声明已注册的模板标识和内容映射。宿主不支持卡片时使用预先约定的降级方案。

一个回合可包含零次或多次工具调用，调用走宿主协议，不把调用文本当作最终回复。明确选择纯 JSON、纯文本、文本加卡片或仅工具操作；只有契约明确允许静默完成时才可无最终回复。错误分支同样要指定输出形态。

## 二、JSON 约束

1. 实际工具入参和纯 JSON 答复均不得带 Markdown 围栏、行内注释、说明文字或省略号。本文围栏仅用于排版。
2. 按接口约定保留键名，新字段优先使用 camelCase。未知字段默认不透传，宜用 `additionalProperties: false` 约束。
3. 区分缺失、空字符串、空数组和 `null`。必填数组即使为空也用 `[]`；仅在 Schema 明确允许时使用 `null`。不能用虚构默认值掩盖缺参。
4. 只从已验证的返回中选取允许公开的字段，防止新增内部字段随整对象复制到输出。检查嵌套结构、文本、卡片及异常分支。

## 三、可选序列化字段 metadataJson

若接口约定 `metadataJson` 存放 JSON 字符串，先构造对象，再用 `JSON.stringify` 或等价函数序列化一次，将所得字符串放入外层对象。接收时先检查类型，再解析一次核对内容。未约定该字段的任务应省略它；它不属于 `lookup_book` 的入参或公开结果。

正确示例：

```json
{"metadataJson":"{\"source\":\"demo\"}"}
```

反例（外层 JSON 合法，但值是对象，按 R007 应发出 warn）：

```json
{"metadataJson":{"source":"demo"}}
```

## 四、强类型示例：book-lookup

只读调用 `lookup_book(catalogId)` 命中后，原始记录可能包含：

```json
{
  "title": "云上书架",
  "author": "虚构作者",
  "internalId": "demo-internal",
  "debugToken": "demo-debug",
  "requestId": "demo-request"
}
```

最终对外结果为 `{"title":"云上书架","author":"虚构作者"}`。禁止返回其余字段名或值。缺少 `catalogId` 时不调用工具，返回 `{"failReason":"MISSING_REQUIRED_CONTEXT"}`；明确未找到用 `NOT_FOUND`，工具异常用 `TOOL_FAILED`。本例的成功与失败结果互斥：

```json
{
  "oneOf": [
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["title", "author"],
      "properties": {
        "title": {"type": "string", "minLength": 1},
        "author": {"type": "string", "minLength": 1}
      }
    },
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["failReason"],
      "properties": {
        "failReason": {
          "enum": ["MISSING_REQUIRED_CONTEXT", "INVALID_INPUT", "NOT_FOUND", "TOOL_FAILED", "INVALID_OUTPUT"]
        }
      }
    }
  ]
}
```

失败子集对应[步骤映射](04-failreason-enum.md)，其他任务从全局枚举选取自己的子集。Schema 只能约束结果形状；是否根据正确输入、实际返回和正确路径构造结果，需要另行核验。

## 五、替代展示格式

若另一个任务要求自然语言回复，可采用以下文本模板，不要附加到约定为纯 JSON 的结果后：

```text
answer:
《云上书架》的作者是虚构作者。
```

文本只引用可信数据，原始内容缺失或非法时使用预设兜底。简短问答可设 500 字软上限，深度分析可设 2000 字，具体取决于宿主。卡片也只绑定可见字段，不能嵌入原始响应或日志。示例：

```json
{"template":"book-summary","data":{"title":"云上书架","author":"虚构作者"}}
```

## 六、静态检查与人工核验

- R007 对示例中直接传对象的 `"metadataJson": {` 应发出 warn，不要求声明该字段，也不保证字符串内部是有效 JSON。
- R009 应检查 `answer:` 块中的 `internalId`、`debugToken`、`requestId` 并发出 warn。它不覆盖所有通道、其他敏感字段或隐藏字段名后泄露的值。
- 人工核对 Schema 有效性、实际调用是否为纯 JSON、序列化层数和字段白名单。用真实执行或受控替身的观测结果验证输出，不以 lint 通过代替语义评测。
