# 客户端接入与排错 · Client setup

[简体中文](../README.md) · [English](../README.en.md) · [日本語](../README.ja.md)

在左侧选应用，保存模型池和分级规则，再点接入。从 0.3 系列升级时，给每个应用重新接入一次，启动参数会增加 `--client`。通用 MCP 配置沿用全局策略。供应商、价格和项目授权由各应用共用。

Select the app in the sidebar and connect it. Reconnect once when upgrading from 0.3 so the MCP process receives the client identity. Model pools and level overrides are per app. Provider permissions are shared.

| 应用 · Client | 默认配置文件 · Default location | 怎么检查 · Check |
| --- | --- | --- |
| Codex | `~/.codex/config.toml`, `~/.codex/AGENTS.md` | Restart |
| [Claude Code](https://code.claude.com/docs/en/mcp) | User MCP entry in `~/.claude.json` | Restart, then `/mcp` |
| [Google Antigravity](https://antigravity.google/docs/ide/mcp) | `~/.gemini/config/mcp_config.json` | Refresh MCP or restart App, IDE or CLI |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/mcp/mcp-client) | `~/.dsh/profiles/<profile>/cordis.patch.yml` | Use desktop or web, then restart that profile |
| [Pi](https://docs.pi.dev/latest/mcp) | `~/.pi/agent/mcp.json` | `/reload`, then `/mcp` |
| [Pi extension](https://docs.pi.dev/latest/extensions) | `~/.pi/agent/extensions/agent-switch.ts` | Alternative for versions with extensions and TypeBox. Use one Pi integration at a time |
| [OpenCode](https://opencode.ai/docs/mcp-servers/) | `~/.config/opencode/opencode.jsonc` if present, otherwise `opencode.json` | Restart, then `opencode mcp list` |

## 怎么知道接通了

让主 Agent 调用 `model_catalog`，看它列出来的模型和你勾选的是否一致。再让它对当前项目调用 `preview_route`，试一个 L2 编码任务。这两步都在本地完成。

分配符合预期，就用 `delegate_task` 跑一个小任务。几个互相独立的任务可以用 `parallel_tasks`。到「调用记录」看结果。

## 常见问题

| 遇到的情况 | 先看哪里 |
| --- | --- |
| 找不到 Agent Switch 的工具 | 在应用页点「接入」，重启客户端。移动过程序目录的话，检查启动路径。 |
| 工具能用，但主 Agent 每次都自己干 | 先明确让它用一次 Agent Switch。想长期这样分配，把应用页给出的指令放进客户端的常驻规则。 |
| 拉取模型报 401 | 核对 API 地址和 Key 是否匹配。0.4.1 会自动去掉密钥首尾空白。 |
| 拉取模型报 404 | 检查地址是否需要带 `/v1`。如果供应商没有列表接口，在「全部模型」手填 Model ID。 |
| 刚拉取的模型没接到任务 | 新模型默认停用。检查启用状态、输入和输出单价、角色、项目授权，以及当前应用有没有选中它。 |
| 还有其他模型，任务却回到了主 Agent | 看这一档有没有指定模型。指定的模型用不了时，改回「智能调度」就能重新从池里选。 |
| 费用显示横线 | 检查单价和供应商返回的用量。缺少计费数据时，这一项留空。 |

## 项目权限

只给某个项目接入 Antigravity 时，把通用配置里的 `agent_switch` 合并到该项目的 `.agents/mcp_config.json`，在 `args` 数组末尾追加两个参数 `"--client", "antigravity"`。再单独给供应商授权。

**授权全部项目**让指定供应商参与当前和未来项目的分配。单次调用以主智能体传入的项目目录为读取范围。撤销全部授权后，单独授权过的目录继续生效。更换供应商 API 地址会清除该供应商的授权。

## 更换目录或取消接入

移动程序前，先退出客户端，备份上表对应的文件，移除 Agent Switch 的旧条目。移动后重新接入。模型、授权和历史记录保存在用户目录，可以沿用。

取消接入时，删除对应的 `agent_switch` 条目。Harness 删除标有 `Agent Switch managed entry` 的块，Pi 扩展版删除扩展文件。Codex 还要删掉 `AGENTS.md` 里从 `<!-- agent-switch:start -->` 到 `<!-- agent-switch:end -->` 的整段。完成后重启客户端。

## Quick checks

Call `model_catalog` to check the pool, then `preview_route` to test a route locally. If the host keeps a task, check project access, the selected pool, role, prices and any pinned model. Imported models start disabled. A 401 usually points to credentials. For a 404, check the base URL or enter the model ID manually.

The host chooses when to delegate. Codex receives a standing rule during setup. For other clients, add the following to your instructions if you want routine delegation.

> Use Agent Switch for independent subtasks. Pass the absolute project folder. Use L1 for lookup, L2 for routine coding and L3 for reasoning. Keep sensitive tasks local. Verify results, apply edits and run tests yourself. If native delegation is unavailable, handle that task yourself.

To disconnect, remove the `agent_switch` entry, the Harness block marked `Agent Switch managed entry`, or the Pi extension file. For Codex, also remove the marked block in AGENTS.md. Restart the client.

## 接続を確認するには

まず `model_catalog` でモデル一覧を、次に `preview_route` で振り分け先を確認します。どちらもローカルで実行できます。取り込んだばかりのモデルは無効です。使いたいモデルを有効にして、単価、役割、フォルダーの権限を確認してください。0.3 系列から更新した場合は各アプリを一度接続し直してください。
