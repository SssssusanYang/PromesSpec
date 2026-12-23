# 08 - PromesSpec Skill 骨架与填写示例

Skill 是按需加载的能力包，使用 [R101–R106](07-skill-mode-rules.md)。下列命令只创建通用骨架，不会接入目录服务。随后各节演示如何把骨架改写为虚构的 `book-lookup`，不是要求所有 Skill 都采用这个接口。

## 一、生成骨架

```bash
promes-spec init book-lookup --type skill \
  --description "当用户希望按目录编号查询书名和作者时，使用本技能进行只读查询，不用于修改记录。"
promes-spec lint book-lookup/SKILL.md --json
```

默认在当前目录创建同名子目录，可用 `--output-dir` 指定父目录；若目标目录已存在，先检查内容，不覆盖。`name` 与目录名一致，只用小写字母、数字和单个分隔连字符。

```text
book-lookup/
├── SKILL.md
├── references/
│   └── rules.md
└── scripts/
    └── run.py
```

保持主文件精简。`references/` 放可独立阅读的细则，`scripts/` 放确定性计算，静态模板或图片按需放入 `assets/`。生成的脚本只是占位实现，必须替换或移除相应步骤。

## 二、SKILL.md 填写示例

````markdown
---
name: book-lookup
version: 0.1.0
description: |
  当用户希望按目录编号查询书名和作者时，使用本技能进行只读查询，不用于修改记录。
---

# 书目查询

## 何时使用

只按明确的目录编号查书。不要用本技能搜索相似书名或修改记录。

## 输入契约

输入为 JSON 对象，catalogId 必须为非空字符串。禁止使用历史值补齐。

## 工作流

1. 按 references/rules.md 校验输入。缺少 catalogId 时直接返回 MISSING_REQUIRED_CONTEXT，禁止调用工具。
2. 仅在输入合法时只读调用 lookup_book(catalogId) 一次。未找到返回 NOT_FOUND；工具异常返回 TOOL_FAILED。
3. 命中时按 scripts/run.py 的过滤规则校验记录，只保留 title、author。若记录非法则返回 INVALID_OUTPUT。
4. 按下列格式输出单个 JSON 对象，不附加原始记录、异常文本或调试信息。

## 输出格式

成功示例：

```json
{"title":"云上书架","author":"虚构作者"}
```

失败示例：

```json
{"failReason":"MISSING_REQUIRED_CONTEXT"}
```

## 错误处理

输入存在但类型或长度不合法时返回 INVALID_INPUT，不调用工具。任何失败均立即停止，不自动重试。
````

## 三、references/rules.md 填写示例

```markdown
# 书目查询规则

- Context：仅在收到有效 catalogId 时查询一本书；缺参或输入非法时零调用。
- Capability：lookup_book 只读，命中返回 title、author、internalId、debugToken、requestId。
- Constraint：每次请求至多一次。只允许前两个字段外显，内部字段名和值都不能透传。
- 明确未找到与调用异常分开处理；不得将残缺记录当作未找到。
```

## 四、scripts/run.py 替换示例

下面的脚本只过滤已命中的记录，不执行查询。通过标准输入传入单个 JSON 对象，标准输出为单行 JSON，失败退出码为 1。

```python
"""过滤书目记录。用法：将命中记录作为 JSON 传入 python3 scripts/run.py 的标准输入。"""

import json
import sys


def main() -> int:
    try:
        record = json.load(sys.stdin)
    except json.JSONDecodeError:
        record = None
    fields = ("title", "author")
    if not isinstance(record, dict) or not all(
        isinstance(record.get(key), str) and record[key] for key in fields
    ):
        print(json.dumps({"failReason": "INVALID_OUTPUT"}))
        return 1
    print(json.dumps({key: record[key] for key in fields}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## 五、验收

替换所有占位内容后再次运行 lint。人工核对触发边界、引用文件和输出示例，并用受控替身试验成功、缺参、未找到、工具异常和残缺记录。确认禁显值没有混入可见文本。若宿主未提供查询工具，只能验证离线过滤逻辑，不得声称已完成查询或端到端验收。
