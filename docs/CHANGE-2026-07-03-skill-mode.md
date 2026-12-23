# Skill Mode：创建与检查按需使用的指令包

Agent 提示词描述一个任务从输入到输出的完整约定。Skill 描述何时调用某项能力、需要哪些材料、按什么步骤执行。两者写法不同，所以 `lint` 使用两套规则。

这里的 Skill 指以 `SKILL.md` 为入口的指令包。项目中的 [skills/](../skills/) 是供外部环境参考的工作流说明，不是创建 Skill 的默认输出位置。

## 创建一个 Skill

在已安装 CLI 的环境中执行。请先确认 `local-skills/format-notes/` 尚不存在：

```bash
promes-spec init format-notes --type skill --output-dir local-skills \
  --description "当用户要求整理阅读笔记格式时，务必使用本技能统一标题与列表，并保留原文。"
promes-spec lint local-skills/format-notes/SKILL.md --json
```

`init` 默认创建 Agent，只有显式选择 `--type skill` 才创建 Skill。`--output-dir` 指向父目录，省略时使用当前目录。创建后逐一完善：

- `SKILL.md`：写清触发场景、输入要求、执行步骤、输出示例和失败处理。
- `references/rules.md`：存放按需阅读的详细规则，脱离主文件也应读得懂。
- `scripts/run.py`：替换示例逻辑，单独验证输入、输出和失败行为。`lint` 不执行脚本。

如有静态资源，可自行添加 `assets/`。创建成功只代表骨架已写出，不代表技能已经安装或启用。

## 自动识别：任一条件成立即可

未传 `--type` 时，`lint` 按以下两个条件做逻辑或（OR）判断：

1. 文件名严格等于 `SKILL.md`，区分大小写。
2. 文件开头存在由 `---` 包围的合法 YAML 映射，且包含 `name` 键。

任一条件满足就检查 Skill 规则 R101–R106。两者都不满足时检查 Agent 规则 R001–R009。**识别出类型与通过规则是两件事**：

- `SKILL.md` 即使缺少开头的 YAML，也会进入 Skill Mode，并报告元信息问题。
- 其他文件名只要带有效的 `name` 键也进入 Skill Mode，但文件名可能不符合目录规则。
- `name` 键存在但值不合规时，仍会按 Skill 检查，再报告命名问题。

先看文本输出的 `[mode: skill]` 或 JSON 的 `detected_type`、`detection_reasons`。诊断时可以用 `promes-spec lint <文件> --type skill` 或 `promes-spec lint <文件> --type agent` 显式指定规则集。指定模式不会修改源文件。

## 逐项检查

### R101 和 R102：入口与元信息

主文件使用标准名称，`name` 与所在目录名完全一致。名称仅含小写字母、数字和分隔用的单个连字符。`description` 应同时表达用途和触发条件，避免只写“处理笔记”。例如：

```yaml
---
name: format-notes
description: 当用户要求整理阅读笔记格式时，务必使用本技能统一标题与列表，并保留原文。
---
```

### R103 和 R104：步骤与输出

把“适当整理”改成可执行的编号步骤，例如“识别标题层级”“统一列表标记”“核对正文与输入一致”。声明输出格式时，给出完整的代码块示例。若没有正文，明确是停止、请求补充还是返回错误。

### R105 和 R106：内容组织与配套文件

主文件只保留每次都要用的指令。把长表格、参考数据和脚本移到配套目录，检查引用能否找到、脚本是否有用途说明，以及文件是否仍是空白占位。详细要求见[规则说明](../specs/07-skill-mode-rules.md)和[模板](../specs/08-skill-template.md)。

## 如何验收

1. 再次运行 `promes-spec lint local-skills/format-notes/SKILL.md --json`，逐条核对 `findings`。检查 `passed` 的同时也要阅读警告。
2. 在目标环境中分别测试应该触发、不应触发和输入缺失的情况。对照原文检查是否只改变了允许修改的格式。
3. 若修改了检测逻辑，在安装了开发依赖的项目根目录运行 `python -m pytest tools/tests/test_skill_lint.py`。

Skill Mode 专用命令仅有 `init` 和 `lint`。`status`、`eval` 与 `publish` 面向 Agent 注册表，不能作为 Skill 的运行、判分或分发工具。

## License

Internal use only.
