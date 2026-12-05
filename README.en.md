# <img src="docs/icon.png" width="42" align="absmiddle" alt=""> Agent Switch

[简体中文](README.md) · **English** · [日本語](README.ja.md)

**Let Codex and Claude Code hand routine work to cheaper models. Save your main model’s quota for the hard parts.**

I’d ask Codex where a function was called and watch it spend part of my quota on a high-end subagent. I already had API access to smaller models that could do the lookup. I wanted Codex to use them.

Agent Switch gives each coding agent its own pool of models. Pin a model to a task level or let the router pick one based on capability and cost.

**[Download for Windows (x64)](https://github.com/hcw567666/Agent-Switch/releases/latest/download/Agent-Switch-Windows-x64.zip)** · [Release notes](https://github.com/hcw567666/Agent-Switch/releases/latest)

Extract the ZIP and open `Agent Switch.exe`. The interface is in Chinese. The setup steps below use the labels shown in the app.

[Connect a client](docs/clients.md) · [Run from source](docs/build.md) · [View the app list](docs/apps.png)

![A local preview routes a Codex coding task to Qwen. Sample data.](docs/overview.png)

## What I’d delegate

Suppose a customer was charged twice for one order.

| Task | Who handles it |
| --- | --- |
| Find every call that can trigger a charge. Return files and line numbers. | A cheap model |
| Trace the retry path. Could a timeout cause a second charge? | A reasoning model such as DeepSeek |
| Check the explanation, fix the bug and add a regression test. | Codex |

The host delegates through MCP. External workers can read files in an authorized project and propose patches. The host checks their findings, edits files and runs tests.

I can pin L2 tasks to DeepSeek in Claude Code and let Codex pick the cheapest eligible model for the same task.

<details>
<summary>See the model pool and level overrides for Claude Code</summary>

![Claude Code with a pinned L2 model](docs/profile.png)

</details>

## First run

1. **API 供应商** — Add a base URL and API key for an OpenAI Chat Completions compatible provider.
2. **全部模型 → 一键拉取模型** — Import the model list. Edit a model, choose its capability and roles, enter input and output prices in USD per million tokens, then enable it.
3. **项目授权** — Choose which project folders the provider may receive code from. **授权全部项目** includes future projects.
4. **应用** — Choose a client in the sidebar, select its models and save the rules. Click **接入**, then restart or reload the client.

Try a few levels in **调度总览**. The preview runs locally. Then ask your agent:

> Use Agent Switch to send a cheap model to find this project’s entry point. Check its answer. Tell me the file, which model handled the lookup and what it cost.

**调用记录** shows the caller, worker, reported tokens and estimated API spend. Planning and review still use your host’s quota.

## Routing defaults

The host assigns the difficulty. L0 uses local tools. L1 covers lookups, L2 routine coding and L3 reasoning. For these three levels the router checks project access, role and capability, then compares the expected cost of both input and output. It skips models with missing prices by default.

At L4 the host decides whether to use a native subagent. L5 stays with the host. Pinning a model overrides the level and price filters. Sensitive tasks and tasks with no eligible worker return to the host.

## Clients

Codex, Claude Code, Google Antigravity, OpenCode, Pi and DeepSeek Harness. Harness Desktop and Web have separate settings. Other stdio MCP clients can use the generic configuration on the apps page.

Codex setup adds routing instructions to `AGENTS.md`. For other clients, copy the suggested instructions into your standing rules. Once configured, the client starts the service on demand. You can close the window.

[Configuration, upgrades and troubleshooting](docs/clients.md) · [Build and test](docs/build.md)

Keep `~/.agent-switch/state.sqlite3` private. It stores API keys in plain text alongside provider settings, grants and usage history.

## License

[MIT](LICENSE) © 2026 hcw567666 · [Client icon license](desktop/icons/LICENSE.txt)
