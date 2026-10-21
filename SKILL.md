---
name: agent-kit-manager
description: Manage reusable skills, plugin repositories, MCP configuration, and agent rules in agent-kit. Use when finding or introducing skills to a project, collecting or updating plugins, organizing kit assets, or syncing agent-kit.
---

# Agent Kit Manager

## 目标

统一管理 skill、插件仓库、MCP 等跨工程复用资产，按需引入，减少项目上下文大小。`agent-kit`（`~/.agent-kit` 指向的仓库）保存资产源码；独立 skill 通过链接引入，插件由目标 agent 的插件机制安装或启用，运行时缓存不作为源码维护。

适用于“从 kit 找 skill / 引入工程”“收录或更新插件”“同步 kit”等请求（find skills, introduce a plugin to a project, collect or update a plugin, sync kit）。

1. 识别用户意图，并在后台运行本 skill 的 `scripts/sync.py`。等待结果后继续。
2. 若同步未完成，按返回的 `message` 处理；需要初次配置时阅读 [setup.md](references/setup.md)。若用户只要求同步，成功后结束。
3. 按意图进入对应流程；skill 的目录、分类与链接规则以 [organization.md](references/organization.md) 为准：
   - 检索并引入（新建工程或工程需要能力补充时）：运行 `python3 scripts/list.py` 读取 kit 的 JSON 目录，结合当前工程特征给出候选与理由。候选的 `plugin` 非空时建议引入整个插件，确认后按 [skill_setup.md](references/skill_setup.md) 处理；独立 skill 确认后建立链接。
   - 创建并入库：可复用的默认存入 kit。
   - 收录插件：把完整仓库作为子模块拉入 kit；收录与工程启用分开，见 [skill_setup.md](references/skill_setup.md)。
   - 更新 skill 或插件：按其来源（`.source.json` 或 submodule）拉取新版本，插件内的 skill 随整个插件更新；细节见 [skill_update.md](references/skill_update.md)。
   - 整理分类：调整 kit 内 skill 的分类与路径，并同步修复相关链接。
   - 配置 MCP：阅读 [mcp_setup.md](references/mcp_setup.md)；设置规则条目：阅读 [clauses_setup.md](references/clauses_setup.md)。
4. 引入与创建的具体步骤阅读 [skill_setup.md](references/skill_setup.md)；只适用于当前工程的内容直接在工程中处理，不进入 kit。
5. 若 `agent-kit` 仓库发生变更，提交并推送这些变更。
