# Agent Switch v0.4.1

找文件、查调用链、整理日志，这些活我想交给便宜的小模型。等到要判断原因、改代码、跑测试，再让主 Agent 来。

Agent Switch 把手里的 API 接到一起。Codex、Claude Code、Google Antigravity、OpenCode、Pi 和 DeepSeek Harness 都能用。每个应用可以单独选模型，也可以只固定某一级任务，其他等级自动分配。

## Windows 怎么装

在本页 **Assets** 里下载 **Agent-Switch-Windows-x64.zip**。完整解压，放到打算长期使用的目录，双击 **Agent Switch.exe**。程序自带 Python，窗口使用 Windows WebView2。

## 这一版改了什么

- 「全部模型」可以一次拉取所有供应商的模型。已有配置保留，新模型默认停用。
- 自动清理 API Key 首尾的空白，修复粘贴密钥后获取模型报 401 的问题。
- 每个应用有独立模型池。L0 到 L5 都能单独指定模型，也能随时切回智能调度。
- 在「调度总览」选应用和项目就能试算。「调用记录」能看到实际分配和估算费用。

## 从旧版升级

沿用原来的应用目录，模型、密钥和授权保存在用户目录。从 0.3 系列升级时，给用过的客户端重新点一次「接入」，然后重启客户端。已接入 0.4.0 且路径没变的，直接更新程序即可。

## English

Download **Agent-Switch-Windows-x64.zip** under Assets, extract the entire folder and run **Agent Switch.exe**. The UI is in Chinese. Version 0.4.1 adds bulk model import and trims whitespace from API keys. If upgrading from 0.3, reconnect each client once to enable per-app routing.

## 日本語

Assets の **Agent-Switch-Windows-x64.zip** を展開し、**Agent Switch.exe** を開いてください。画面は中国語です。0.4.1 ではモデルの一括取り込みに対応し、API キーの前後に空白が入ると認証に失敗する問題を修正しました。0.3 系列から更新する場合は各アプリを一度接続し直してください。
