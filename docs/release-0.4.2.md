# Agent Switch v0.4.2

修复了项目授权撤销时的路径匹配问题。旧版在授权和撤销使用不同路径写法时，可能仍保留授权。新版会识别指向同一目录的路径，也能移除已删除目录的授权记录。

**建议从 v0.4.1 升级。** 在下方 Assets 下载 `Agent-Switch-Windows-x64.zip`，退出应用和已接入的客户端，解压到原安装位置，再重启。打开「项目授权」检查列表，撤销仍然存在的多余授权。若开启了「全部项目」，请同时检查这一项。

首次安装请完整解压，双击 **Agent Switch.exe**。[使用说明](https://github.com/hcw567666/Agent-Switch#readme)

## English

Fixes a case where a project grant could remain active if the same folder was spelled differently at revocation. Upgrade from v0.4.1, restart connected clients and review existing grants, including all-project grants.

## 日本語

同じフォルダーでもパスの表記が異なると、アクセス許可が取り消されずに残る問題を修正しました。更新後は接続先のアプリも再起動し、「项目授权」で個別の許可と全プロジェクトへの許可を確認してください。
