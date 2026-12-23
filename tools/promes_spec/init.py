"""promes-spec init <identifier> [--type agent|skill] - scaffold a new prompt.

- `--type agent`（默认）：在 registry/prompts/<id>/v1.md 生成 11 段 markdown 骨架
- `--type skill`：在 <output_dir>/<id>/SKILL.md 生成符合 Anthropic Skill 规范的骨架
  （含 frontmatter + 工作流 + 输出示例，本身通过 R101-R106 lint）
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from textwrap import indent

import click

from .manifest import ensure_agent_entry
from .paths import cases_dir, find_workspace_root, prompts_dir


SPEC_SKELETON = """# {agent_id_zh} - Agent Prompt Spec

> 本 spec 由 PromesSpec 托管。修改前请阅读 [`specs/00-principles.md`](../../../specs/00-principles.md) 与 [AGENTS.md](../../../AGENTS.md)。

---

## 1. 元信息

- agent_id: `{agent_id}`
- version: `v1`
- owner: `{owner}`
- domain: `TODO`
- runtime_target: `TODO`
- created_at: `{today}`

---

## 2. 核心目标（30 字以内主线）

```
TODO: 一句话主线
```

---

## 3. 核心角色（L1 身份层）

主 Persona：`P-Executor`（参见 [`specs/01-block-library.md`](../../../specs/01-block-library.md)）

```
你是确定性流程执行器（非分析专家）。所有结论必须来自工具返回。
TODO: 追加本 Agent 的特化能力边界
```

---

## 4. 允许工具列表（L2 工具感知层，3C 化）

参见 [`specs/02-3c-tool-template.md`](../../../specs/02-3c-tool-template.md)。

### TODO_TOOL_1
- Context（适用场景）：TODO
- Capability（能力）：TODO
- Constraint（约束）：TODO

---

## 5. 上下文字段约定（L9/L10）

### 必填字段
| 字段名 | 类型 | 说明 | 别名 |
|--------|------|------|------|
| TODO_FIELD | string | TODO | - |

---

## 6. 执行流程（L3 协议层）

### 流程概览
```mermaid
flowchart TD
    Start[第1步 校验] --> Step2[第2步 ...]
    Step2 --> ErrEnd[异常终止]
```

### 详细步骤
TODO

### 决策跳转总表
| 当前步骤 | 判断条件 | 下一步 |
|----------|----------|--------|
| 第1步 | TODO | 第2步 |

---

## 7. 输出格式（L4 格式层）

参见 [`specs/03-output-schema.md`](../../../specs/03-output-schema.md)。

TODO

---

## 8. 异常终止（L5 约束层）

参见 [`specs/04-failreason-enum.md`](../../../specs/04-failreason-enum.md)。

### failReason 映射表
| 触发步骤 | failReason 取值 |
|----------|-----------------|
| 第1步 必填字段缺失 | MISSING_REQUIRED_CONTEXT |

### 通用禁忌
- 只输出允许公开的字段，禁止泄露内部标识或调试数据
- 禁止编造工具未返回的数据

---

## 9. 典型轨迹（Few-shot，末尾硬控）

### Good case
TODO

### Bad case
TODO

---

## 10. 持久记忆约定（选填）

- 是否使用跨 session 记忆：否

---

## 11. 评测说明

- golden cases 路径：`cases/golden/{agent_id}.jsonl`
- 上线门槛：参见 [`specs/06-eval-gate-policy.md`](../../../specs/06-eval-gate-policy.md)
"""


SKILL_TEMPLATE = """---
name: "{skill_name}"
version: 0.1.0
description: |
{description}
---

# {skill_name}

## 何时使用

TODO：一句话说明用户在什么场景下 **务必** 调用本 Skill；建议列出触发关键词
（中英文各 2-3 个），让调用方一眼识别。

## 工作流

按顺序执行下列步骤，禁止跳步：

1. 读取用户输入并校验完整性；如缺失必填字段，立即返回错误。
2. 按 [references/rules.md](references/rules.md) 中的规则解析输入。
3. 调用 `scripts/run.py <input>` 得到结构化结果。
4. 按下方"输出格式"章节返回最终结果。

> 每步都以祈使句给出唯一动作；避免"可以/建议/也许"。关键约束必须解释"为什么"。

## 输入契约

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `input` | string | 是 | 用户原始需求 |

## 输出格式（完整示例，不可省略）

```json
{{
  "status": "ok",
  "result": {{
    "summary": "TODO",
    "details": []
  }}
}}
```

字段说明：
- `status`：`ok` / `error`
- `result.summary`：一句话总结
- `result.details`：详细项列表

## 常见错误 & 兜底

| 错误类型 | 触发条件 | 兜底动作 |
|---|---|---|
| MISSING_INPUT | 必填字段缺失 | 直接返回 `{{"status":"error","code":"MISSING_INPUT"}}` |

## 参考资料

- [references/rules.md](references/rules.md) —— 详细规则（按需加载）
- [scripts/run.py](scripts/run.py) —— 确定性计算脚本

> **渐进式披露原则**：本 SKILL.md 只保留常驻指令；参考数据、长脚本、模板下沉到
> references/ scripts/ assets/ 三个目录，避免主文件膨胀（>500 行会被 R105 警告）。
"""


REFERENCES_STUB = """# {skill_name} - Rules Reference

> 本文件是 Skill 主文件按需加载的参考数据，应能被 **独立读懂**。
> 不要把它写成 SKILL.md 的"片段碎块"。

## 规则清单

TODO：列出详细规则、枚举、决策表等，只有 SKILL.md 需要时才被加载。
"""


SCRIPTS_STUB = '''"""run.py — {skill_name} 的确定性计算脚本。

Usage:
    python3 run.py <input>

Output:
    单行 JSON，字段 status / result；下游按行解析，多行输出会被截断。
"""

import json
import sys


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(json.dumps({{"status": "error", "code": "MISSING_INPUT"}}, ensure_ascii=False))
        return 1
    user_input = argv[1]
    result = {{"status": "ok", "result": {{"summary": user_input, "details": []}}}}
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
'''


def cmd_init_skill(
    skill_name: str,
    description: str | None = None,
    output_dir: str | Path | None = None,
) -> int:
    """Scaffold a new Skill under <output_dir>/<skill_name>/ 符合 R101-R106 规范。

    默认 output_dir = 当前工作目录。生成物：
      <skill_name>/
      ├── SKILL.md          （通过 R101-R106 lint 的骨架）
      ├── references/
      │   └── rules.md      （独立可读的规则参考）
      └── scripts/
          └── run.py        （带 docstring 的确定性脚本）
    """
    import re

    if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", skill_name):
        click.secho(
            f"[fail] skill name '{skill_name}' 不合规：仅允许小写字母/数字/连字符，"
            "不以连字符开头结尾，不含连续连字符",
            fg="red",
        )
        return 2

    base = Path(output_dir) if output_dir else Path.cwd()
    skill_dir = base / skill_name

    if skill_dir.exists():
        click.secho(f"[skip] {skill_dir} 已存在", fg="yellow")
        return 1

    if description is None:
        description = (
            f"TODO 一句话说明 {skill_name} 能做什么 + 何时用（覆盖 WHAT/WHEN/关键词），"
            "当用户提到 XXX 关键词时务必使用本 Skill，即便未明确请求也应主动调用。"
        )

    skill_dir.mkdir(parents=True)
    (skill_dir / "references").mkdir()
    (skill_dir / "scripts").mkdir()

    (skill_dir / "SKILL.md").write_text(
        SKILL_TEMPLATE.format(skill_name=skill_name, description=indent(description.strip(), "  ")),
        encoding="utf-8",
    )
    (skill_dir / "references" / "rules.md").write_text(
        REFERENCES_STUB.format(skill_name=skill_name),
        encoding="utf-8",
    )
    (skill_dir / "scripts" / "run.py").write_text(
        SCRIPTS_STUB.format(skill_name=skill_name),
        encoding="utf-8",
    )

    click.secho(f"[ok] 已创建 Skill 骨架 {skill_dir}", fg="green")
    click.secho(f"      ├── SKILL.md", fg="green")
    click.secho(f"      ├── references/rules.md", fg="green")
    click.secho(f"      └── scripts/run.py", fg="green")
    click.secho(
        f"\nNext step: 编辑 {skill_dir}/SKILL.md 中的 TODO 段落，"
        f"然后跑 `promes-spec lint {skill_dir}/SKILL.md` 验收。",
        fg="cyan",
    )
    return 0


def cmd_init(agent_id: str, owner: str, agent_id_zh: str | None = None) -> int:
    """Create v1 spec skeleton, empty golden case file, and register in manifest."""
    root = find_workspace_root()
    spec_dir = prompts_dir(root, agent_id)
    v1_path = spec_dir / "v1.md"

    if v1_path.exists():
        click.secho(f"[skip] {v1_path} already exists", fg="yellow")
        return 1

    spec_dir.mkdir(parents=True, exist_ok=True)
    content = SPEC_SKELETON.format(
        agent_id=agent_id,
        agent_id_zh=agent_id_zh or agent_id,
        owner=owner,
        today=date.today().isoformat(),
    )
    v1_path.write_text(content, encoding="utf-8")
    click.secho(f"[ok] created spec skeleton: {v1_path}", fg="green")

    # initialize empty case files
    for kind in ("golden", "adversarial"):
        case_path = cases_dir(root, kind) / f"{agent_id}.jsonl"
        case_path.parent.mkdir(parents=True, exist_ok=True)
        if not case_path.exists():
            case_path.write_text("", encoding="utf-8")
            click.secho(f"[ok] created empty case file: {case_path}", fg="green")

    # register in manifest
    ensure_agent_entry(root, agent_id, owner=owner)
    click.secho(f"[ok] registered {agent_id} in manifest.yaml", fg="green")

    click.secho(
        f"\nNext step: open {v1_path.relative_to(root)} and fill in the TODO sections, "
        "or call /generate skill in Cursor.",
        fg="cyan",
    )
    return 0
