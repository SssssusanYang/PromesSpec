# 多工作区：共享规约，隔离项目数据

如果只想运行 `book-lookup` 示例，直接在 PromesSpec 根目录按[快速开始](../QUICKSTART.md)操作。需要独立管理其他任务的提示词、用例、报告和别名时，再创建新的工作区。

## 1. CLI 如何定位工作区

Agent 的 `init`、`status`、`eval` 和 `publish` 从当前目录开始逐级向上查找，选择第一个同时具备以下五个目录的位置：

- `specs/`：写作规约、模板与质量门槛。
- `skills/`：可选的工作流说明。
- `tools/`：工具代码。
- `registry/`：当前项目的提示词版本、清单、报告和别名。
- `cases/`：当前项目的用例。

前三项可以用指向框架的相对符号链接，也可以是本地目录。后两项应由各工作区独立持有。定位逻辑见 [paths.py](../tools/promes_spec/paths.py)，它检查目录是否存在，不要求一定是链接。

`lint` 和 `diff` 直接读取指定文件。`init --type skill` 使用 `--output-dir` 指定的目录，默认使用当前目录，不会自动放入某个 Agent 的注册表。

## 2. 建立一个同级工作区

假设框架目录名为 `PromesSpec`。下面的命令从框架根目录开始，适用于支持符号链接的 POSIX 环境。确保已按[快速开始](../QUICKSTART.md)安装 CLI，且同级目录 `notes-workspace` 尚不存在。

```bash
. .venv/bin/activate
mkdir ../notes-workspace && cd ../notes-workspace
```

确认上一条命令成功、当前目录确为 `notes-workspace` 后继续。若目录已存在，先检查其内容，不要覆盖原有目录或链接。

```bash
ln -s ../PromesSpec/specs specs
ln -s ../PromesSpec/skills skills
ln -s ../PromesSpec/tools tools
mkdir -p registry/prompts registry/eval-results
mkdir -p cases/golden cases/adversarial
```

相对链接以链接所在目录为基准。框架目录名不同时，替换三条链接命令中的 `PromesSpec`。请把共享目录视为只读：通过链接编辑，改动也会出现在框架和其他工作区中。

## 3. 先确认位置，再写入

```bash
pwd
promes-spec status reading-notes --json
```

全新工作区里，未创建的 `reading-notes` 应显示 `stage: empty`。若出现意外的已有版本，先确认当前位置、项目名和 `registry/` 指向。确认无误后运行一次：

```bash
promes-spec init reading-notes --display-name "阅读笔记"
promes-spec status reading-notes
```

检查当前工作区内的 `registry/prompts/reading-notes/v1.md`、`registry/manifest.yaml`、`cases/golden/reading-notes.jsonl` 和 `cases/adversarial/reading-notes.jsonl`。骨架需要手动完善，两组用例初始为空。

预置的 `book-lookup` 只在框架工作区中。不要为了让新工作区能看见它而共享 `registry/` 或重复初始化样例。

## 4. 日常使用与升级

填完新提示词和用例后，从 `notes-workspace` 根目录执行：

```bash
promes-spec lint registry/prompts/reading-notes/v1.md
promes-spec eval reading-notes --version v1 --cases all
promes-spec status reading-notes --json
```

`eval` 只写入当前工作区的结构报告。语义判分和回归在外部执行，证据应与项目、候选版本和用例集一一对应。发布到 `production` 前仍需自行核验[全部 Gate](../specs/06-eval-gate-policy.md)。

升级框架时，先记录当前规约与 CLI 版本，再挑一个工作区复查代表性文件。比对 `lint --json` 的规则编号、模式和严重级别，确认关键用例的预期没有变化，再决定是否同步其他项目。

若工作区需独立升级，可使用固定版本的本地框架副本和单独的 Python 环境。符号链接只影响文件访问；终端实际执行哪个 `promes-spec` 取决于激活的环境，可用 `command -v promes-spec` 与 `promes-spec --version` 核实。

## 5. 常见问题

- **找不到工作区**：检查五个目录是否齐全、符号链接目标是否存在。进入共享链接的子目录后，真实路径可能位于框架内，请回到目标工作区根目录执行有写入的命令。
- **报告出现在其他项目**：确认执行时的当前目录。嵌套工作区会优先选中最近满足条件的目录；建议各工作区平级放置。
- **不能创建符号链接**：把前三个共享目录复制到工作区，记录来源版本并安排手动同步。不要复制其他项目的注册表和用例。
- **重新打开终端后找不到命令**：在 `notes-workspace` 中使用 `. ../PromesSpec/.venv/bin/activate` 激活先前创建的环境。

## License

Internal use only.
