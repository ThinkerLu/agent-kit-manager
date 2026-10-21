# 组织约定

## 目录

不限制 skill 的位置与层级：`scripts/list.py` 会递归扫描整个 kit 的 `SKILL.md`，放在任何位置都能被检索到。

- 尽量模仿现有结构、就近归类（如 `skills/global/`、`skills/kb/`、`skills/cloudmusic/<子类>/`）。
- `global`：初始约定分类，存放常驻全局链接的 skill（如 agent-kit-manager 自身）；需要常驻全局时移入 `global`，不再常驻的移回主题分类。
- 其他分类：按主题生长，名称与数量由用户与 agent 决定，不预设、不固定。
- 新增 skill 时先列出现有结构，能归入就归入；没有合适的再新建，并与用户确认名字。

## 存储形态

- 自用沉淀：直接放 kit 目录。
- 独立仓库（自己的或第三方的）：git submodule；在其内部修改前先 `git switch main`（submodule 默认停在 detached HEAD），推送后在 kit 内提交新的指针。
- 插件：完整仓库作为 git submodule 收录，保留清单、skill、脚本及其他配套文件；默认放 `plugins/<仓库名>/`，同一仓库只收录一次，版本由子模块提交指针固定。仓库内可以有多个插件。
- 其他来源：下载后放入，并在 `<skill>/.source.json` 记录来源（`source` 必填；补充说明放 `note`）。

## 链接

以下规则适用于独立 skill。插件内 skill 默认随整个插件引入，不再单独建立 skill 链接；按目标 agent 的插件机制安装或启用。

- 全局：`<agent 全局 skill 目录>/<skill>` → `<kit>/skills/global/<skill>`。
- 项目：`<工程>/.agents/skills/<skill>` → kit 内该 skill 的实际位置；默认放仓库根，模块级需求可放子目录。Codex 从当前目录向上扫描到仓库根，并跟随软链接。
- 链接默认只留在本机，不提交到工程仓库。
- skill 的位置调整后，修复所有受影响的链接。

## 检索

运行 `python3 scripts/list.py`：递归扫描整个 kit，输出 JSON 目录（name、分类、描述、路径、存储形态），用于检索与引入。子模块内的 skill 也标记为 `form: "submodule"`。

每条结果包含 `plugin`：独立 skill 为 `null`；插件内 skill 为对象，包含插件 `name`、相对 kit 的插件根路径 `path`、清单路径 `manifest`、相对插件根的 skill 目录 `skill_path`，以及清单提供的 `version`（若有）。插件归属取最近的祖先插件根；支持根目录 `plugin.json`、`.codex-plugin/plugin.json`、`.claude-plugin/plugin.json`，同根按此顺序识别。

清单版本仅用于展示，收录的精确版本以子模块提交指针为准。检索时保留插件归属，同名 skill 用插件名和路径区分。
