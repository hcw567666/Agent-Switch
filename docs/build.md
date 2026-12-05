# 从源码运行 / Build from source

[中文](../README.md) · [English](../README.en.md) · [日本語](../README.ja.md)

## 本地开发 / Local development

安装 Python 3.11 或更新版本。Windows 双击 `start.bat`，macOS 和 Linux 运行 `sh start.sh`。首次启动会创建虚拟环境、安装依赖，然后打开浏览器。直接使用 Windows 桌面版可以下载 Release 里的 ZIP。

Python 3.11+. On Windows run `start.bat`. On macOS or Linux run `sh start.sh`. These scripts open the browser interface for development. For the checks below, activate the virtual environment first. The JavaScript syntax check uses Node.js.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
node --check app.js
```

The [client setup guide](clients.md) lists configuration files and reload steps.

The integration test starts an isolated MCP process and a local mock provider. It checks the selected model, token count and estimated cost.

## Windows x64

Run these commands in PowerShell from the repository root. The build uses the .NET Framework C# compiler, PyInstaller and the WebView2 SDK. The target PC needs the WebView2 Runtime.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller
.\desktop\build.ps1
$env:AGENT_SWITCH_TEST_BINARY = "$PWD\dist\Agent Switch\engine\switch-core.exe"
.venv\Scripts\python -m unittest discover -s tests -v
```

Upload `dist/Agent-Switch-Windows-x64.zip` as a GitHub Release asset. Keep the extracted folder together. The window starts a local service and closes it on exit. Each configured client starts its own process with `--mcp --client <id>` over stdio.

## 配置 / Configuration

- `AGENT_SWITCH_HOME` defaults to `~/.agent-switch`. Use the same directory for the app and every connected client.
- `CODEX_HOME` defaults to `~/.codex`.
- If moving an existing installation, back up the Codex config, remove the old `[mcp_servers.agent_switch]` entry and register from the new location.
- MCP tools: `model_catalog`, `preview_route`, `delegate_task`, `parallel_tasks`.

## 发布 Windows 版

也可以在 GitHub Actions 里手动运行 **Windows desktop**。下载构建产物后，取出里面的 `Agent-Switch-Windows-x64.zip` 上传到 Release。发布说明见 [v0.4.1](release-0.4.1.md)。

客户端图标来自 [Lobe Icons](https://github.com/lobehub/lobe-icons)，授权见[图标目录](../desktop/icons/LICENSE.txt)。
