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
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

1. 配置

- 在项目根目录创建 `.env`，并设置 `BOT_TOKEN`（运行 bot 时需要）：

```text
BOT_TOKEN=你的_telegram_bot_token
```

1. 运行 GUI

```powershell
python run.py gui
```

在 GUI 的“排行榜”页可选择时间范围为“今日”以查看当天数据。

1. 运行 CLI

```powershell
python run.py cli leaderboard <chat_id>
python run.py cli users
```

数据库

- 数据库存放在 `data/bot.db`（sqlite）。
- 可直接查看或备份 `data` 目录。

开发

- 依赖在 `pyproject.toml` 中声明，使用 `pip install -e .` 会安装运行所需依赖。

问题与修复

- 已修复：GUI 在读取用户记录（`sqlite3.Row`）时的 AttributeError（某些位置使用了 `.get()` 导致崩溃）。

许可证

自定义（请根据需要补充）
