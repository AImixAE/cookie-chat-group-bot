# 喵喵成长日记 — 管理工具 & Bot

这是一个用于统计群组活跃度与经验值的 Telegram Bot 管理工具（含 GUI 与 CLI）。

主要功能

- 记录消息并为用户分配经验值
- 排行榜（支持昨日/今日/全部）
- 用户管理（查看、编辑经验、删除、导出 CSV）
- 简易统计与数据库信息

快速开始

1. 环境

- Python >= 3.12
- 建议使用虚拟环境：

```powershell
uv sync
```

1. 配置

- 在项目根目录创建 `.env`，并设置 `BOT_TOKEN`（运行 bot 时需要）：

```text
BOT_TOKEN=Your_telegram_bot_token
```

1. 运行 GUI

```powershell
python run.py gui
```

在 GUI 的“排行榜”页可选择时间范围为“今日”以查看当天数据。

1. 运行 CLI

```powershell
uv run run.py cli leaderboard <chat_id>
uv run run.py cli users
```

数据库

- 数据库存放在 `data/bot.db`（sqlite）。
- 可直接查看或备份 `data` 目录。
