# PromesSpec Skill-Mode 规则集（R101-R106）

> 本规则用于按需加载的 `SKILL.md` 能力包。它不同于 Agent 系统提示词，也不同于 `skills/*.mdc` 中用于编排 PromesSpec 生命周期的工作流说明。

---

## 1. 为什么 PromesSpec 要区分两种模式？

Agent 使用[11 段规格](05-spec-template.md)，Skill 通过触发描述选择性加载。两类文档的结构和检查重点不同：

| 维度 | Agent System Prompt | Skill |
|---|---|---|
| **典型格式** | 11 段 markdown | frontmatter YAML + pipeline / 决策手册 |
| **常见目录组织** | `registry/prompts/<id>/vN.md` | `<name>/SKILL.md` + `scripts/` + `references/` + `assets/` |
| **调用方式** | 作为系统指令注入 | 按需加载，具体触发方式取决于宿主 |
| **文档密度** | 精简，控制每轮上下文预算 | 主文件精简，参考资料按需加载 |
| **PromesSpec 规则集** | R001-R009 | **R101-R106** |

例如，Skill 可以用“工作流”描述步骤，不要求套用 Agent 的章节标题，也不要求添加书目查询示例的字段。

---

## 2. Prompt 类型检测

`prompt_type.detect_prompt_type(path)` 按下列优先级判定：

1. 文件名严格为 `SKILL.md` **且** 顶部有合法 YAML frontmatter **且** frontmatter 含 `name` 字段 → **skill**
2. 文件名严格为 `SKILL.md`（未通过 1 的严格判定）→ **skill**（兜底，让 R101/R102 报出问题）
3. 首行 `---` frontmatter 且含 `name` 字段（即使文件名不是 SKILL.md）→ **skill**
4. 其他 → **agent**

CLI 可以用 `--type agent|skill` 强制覆盖自动检测。

---

## 3. R101-R106 六条规则

以下为静态提示。零 error 代表 lint 通过，不保证触发准确、脚本可运行或输出满足契约。

### R101 目录结构

| 规则 ID | 严重度 | 触发条件 |
|---|---|---|
| `R101-skill-md-filename` | ERROR | 文件名不精确等于 `SKILL.md`（大小写敏感），如 `skill.md`、`Skill.md` |
| `R101-unknown-sibling-dir` | WARN | 不属于核心目录 `scripts, references, assets` 或兼容目录 `config, tests, test, examples, example, reviews, docs, spec, specs` |
| `R101-misplaced-file` | WARN | `scripts/` 下出现 `.md/.txt/.rst` 文档；`references/` 下出现 `.py/.sh/.js` 等脚本 |

核心目录按需创建。目录检查忽略隐藏目录、`__pycache__` 和 `node_modules`。脚本、参考资料和静态资源各自独立，避免加载不必要的内容。

### R102 Frontmatter 有效性

| 规则 ID | 严重度 | 触发条件 |
|---|---|---|
| `R102-frontmatter-missing` | ERROR | 缺少 `--- ... ---` YAML frontmatter 或解析失败 |
| `R102-name-missing` | ERROR | frontmatter 无 `name` 字段 |
| `R102-name-format` | ERROR | `name` 违反 `^[a-z0-9]+(-[a-z0-9]+)*$`（仅小写+数字+连字符，非连续/首尾）|
| `R102-name-dir-mismatch` | ERROR | `name` 与所在目录名不一致 |
| `R102-description-missing` | ERROR | 缺少 `description` |
| `R102-description-too-short` | WARN | `description` < 30 字符，复核是否说明能力和适用条件 |
| `R102-description-too-long` | WARN | `description` > 500 字符，复核是否包含无关细节 |
| `R102-description-no-trigger` | WARN | `description` 缺"当…/务必/即使/when/must/always"等触发力关键词 |

`description` 应说明做什么、何时用、何时不用。长度和关键词只能提示风险，不能代替触发测试。

### R103 编号步骤 + 祈使句

| 规则 ID | 严重度 | 触发条件 |
|---|---|---|
| `R103-no-workflow-section` | WARN | 全文没有匹配 `工作流/流程/步骤/Workflow/Steps/Procedure/Pipeline` 的 heading |
| `R103-no-numbered-steps` | WARN | 有工作流章节但缺少编号列表 `1. 2. 3.` |
| `R103-weak-tone` | WARN | “可以尝试/建议/也许/或许”或“maybe/perhaps/might want to”等弱语气表达同一模式出现 ≥3 次 |

每个步骤写明要执行的动作、适用条件与停止条件。

### R104 输出示例完整性

| 规则 ID | 严重度 | 触发条件 |
|---|---|---|
| `R104-missing-output-example` | WARN | 输出章节提到 `JSON/字段/schema/结构` 等，但缺少 `json`、`yaml` 或 `yml` 围栏示例 |

人工检查示例能否正确解析、字段类型是否与实际输出一致。

### R105 渐进式披露

| 规则 ID | 严重度 | 触发条件 |
|---|---|---|
| `R105-skill-file-length` | WARN | SKILL.md > 500 行 |
| `R105-skill-file-length` | ERROR | SKILL.md > 800 行 |
| `R105-inline-code-too-long` | WARN | 单个识别到的代码块 > 40 行（不含围栏） |
| `R105-inline-table-too-long` | WARN | 单个 markdown 表格 > 40 行（含表头）|

核心工作流保留在主文件；参考数据、长脚本、模板分别放入 `references/`、`scripts/`、`assets/`。

### R106 可选目录内容质量

| 规则 ID | 严重度 | 触发条件 |
|---|---|---|
| `R106-script-missing-docstring` | WARN | `scripts/*.py` 前 20 行内无 `"""..."""`；`scripts/*.sh` 前 10 行无 `#` 注释 |
| `R106-reference-missing-h1` | WARN | `references/*.md` 无 `# 标题`（应能独立读懂）|
| `R106-empty-file` | WARN | `scripts/` 或 `references/` 下可读取文件去除首尾空白与 TODO/FIXME/XXX 标记后不足 10 字符 |

---

## 4. CLI 使用

```bash
# 仅在目标目录不存在时初始化
promes-spec init book-lookup --type skill \
  --description "当用户提供目录编号并希望查询书名与作者时，使用本技能进行只读书目查询。"
promes-spec lint book-lookup/SKILL.md --json
promes-spec lint --type skill book-lookup/SKILL.md
# 独立的 Agent 示例，前提是已存在该版本
promes-spec lint --type agent registry/prompts/book-lookup/v1.md
```

骨架结构见[Skill 模板](08-skill-template.md)。JSON 报告的 `detected_type` 与 `detection_reasons` 用于确认分派结果。强制模式不会关闭文件名与目录检查。

---

## 5. 阈值参数总览

| 参数 | 默认值 | 出处 |
|---|---|---|
| `_SKILL_MAX_LINES_WARN` | 500 | R105（比 agent R002 的 600 更严）|
| `_SKILL_MAX_LINES_ERROR` | 800 | R105（与 agent R002 一致）|
| `_LONG_CODE_THRESHOLD` | 40 行 | R105 |
| `_LONG_TABLE_THRESHOLD` | 40 行 | R105 |
| `description` 长度下限 | 30 字符 | R102 |
| `description` 长度上限 | 500 字符 | R102 |
| 弱语气词报警阈值 | 单类型 ≥3 次 | R103 |

阈值定义见 `tools/promes_spec/skill_lint.py`。调整时同步更新本文件和相应测试。

---

## 6. 与 Agent 规则集的关系

- **完全隔离**：R001-R009 只在 agent 型文件运行；R101-R106 只在 skill 型文件运行
- **共享基础设施**：`LintFinding`、`LintReport`、`Severity` 定义在 `lint.py`，两个规则集复用
- **共同入口**：`lint.py::lint_file(path)` 是唯一外部接口，内部按 `detect_prompt_type` 分派
- **共同 render**：`render_report()` 输出 `[mode: skill|agent]` 标签让用户看清走了哪套规则

---

## 7. 人工验收

用应触发和不应触发的请求分别试验，核对输入、参考资料、脚本使用方式、失败出口与输出示例。`init --type skill` 和 `lint` 不负责运行脚本、安装技能或注册 Agent 版本。不要将 Agent 的 `status`、`eval`、`publish` 流程当成 Skill 打包发布流程。
