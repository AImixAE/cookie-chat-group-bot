# 喵喵成长日记 - 使用指南

## 快速开始

### 启动机器人
```bash
export BOT_TOKEN=你的telegram_bot_token
python run.py bot
```

### 启动CLI（命令行管理）
```bash
python run.py cli users                  # 列出所有用户
python run.py cli user 123456           # 查看某用户信息
python run.py cli add-exp 123456 50     # 增加用户经验
python run.py cli leaderboard -101234   # 显示排行榜
```

### 启动 GUI（图形界面）
```bash
python run.py gui
```

---

## GUI 使用详解

### 📊 用户管理标签页
**功能：**
- 搜索用户（按ID或名字）
- 编辑用户经验（三种方式之一）
- 删除用户记录

**编辑经验方式 1：点击"编辑"按钮**
1. 在用户列表中找到目标用户
2. 点击右侧"编辑"按钮
3. 在弹窗中选择操作（增加/减少/设置）
4. 输入数值
5. 点击"确定"

### 🏆 排行榜标签页
**功能：**
- 按时间段查看排行榜（昨日/今日/全部）
- 显示用户排名和经验值

**使用步骤：**
1. 输入聊天ID
2. 选择时间范围
3. 点击"刷新排行榜"

### 📈 统计标签页
**功能：**
- 查询单个用户详细信息
- 显示消息类型统计（昨日vs累计）
- 编辑用户经验（三种方式之二）

**编辑经验方式 2：点击"编辑经验"按钮**
1. 输入用户ID
2. 点击"查询"按钮
3. 点击"编辑经验"按钮
4. 在弹窗中进行操作
5. 自动刷新统计显示

### ⚙️ 高级功能标签页
**功能：**
1. **快速编辑用户经验**（三种方式之三）
   - 输入用户ID
   - 选择操作（增加/减少/设置）
   - 输入数值
   - 点击"执行"

2. **批量操作**
   - 对所有用户统一增加/减少/设置经验
   - 需要确认才能执行

3. **数据导出**
   - 导出所有用户数据为CSV文件
   - 位置：`data/users_export.csv`

4. **数据库信息**
   - 显示用户总数、聊天数、消息总数
   - 显示数据库文件大小

---

## 增加/减少用户经验 - 三种方式对比

| 方式 | 位置 | 特点 | 适用场景 |
|-----|------|------|---------|
| **方式1：用户管理标签** | 👥 用户管理 > 编辑按钮 | 直观，显示用户列表 | 需要同时浏览多个用户 |
| **方式2：统计标签** | 📈 统计 > 编辑经验按钮 | 结合用户详情查看 | 需要查看详细统计数据 |
| **方式3：高级标签快速编辑** | ⚙️ 高级 > 快速编辑框 | 最快速，直接操作 | 频繁编辑单个用户 |

---

## CLI 命令参考

### 用户管理
```bash
python run.py cli users                    # 列出所有用户
python run.py cli user 123456             # 查看用户详情
python run.py cli add-exp 123456 50       # 增加50点经验
python run.py cli add-exp 123456 -20      # 减少20点经验
python run.py cli set-exp 123456 1000     # 设置为1000点
python run.py cli delete-user 123456      # 删除用户（需确认）
```

### 排行榜和统计
```bash
python run.py cli leaderboard -101234 --period=yesterday  # 昨日排行
python run.py cli leaderboard -101234 --period=all        # 全部排行
python run.py cli yesterday-report -101234                # 昨日统计报告
python run.py cli chats                                   # 列出所有聊天
```

### 批量操作
```bash
# 使用 GUI 的"批量操作"功能进行安全的批量编辑
```

---

## 配置文件

### config/config.toml（主要配置）
```toml
[activity]
name = "喵喵成长日记"
description = "..."

[experience]
daily_limit = 150  # 每日经验上限

[experience.points]
text = 1      # 文本消息经验值
photo = 3     # 图片
sticker = 2   # 贴纸
voice = 3     # 语音
```

### config/messages.toml（喵喵语配置）
```toml
[phrases]
meows = ["喵~", "喵喵～", "喵呜~", "(=^･ω･^=)"]
```

---

## Telegram Bot 命令

### 用户命令
```
/myinfo              - 查看个人信息
/leaderboard         - 昨日排行榜
/leaderboard all     - 全部排行榜
/yesterday_report    - 昨日消息统计
```

每日 00:00 自动发送昨日日报。

---

## 数据库

- **位置：** `data/bot.db`（SQLite3）
- **包含的表：**
  - `users`：用户信息和经验值
  - `messages`：消息记录（含时间戳、类型等）

---

## 常见问题

**Q: 如何修改每日经验上限？**
A: 编辑 `config/config.toml`，修改 `daily_limit` 值。

**Q: 怎样快速给某个用户增加经验？**
A: 使用高级标签页的"快速编辑用户经验"功能，直接输入用户ID和数值。

**Q: 可以同时编辑多个用户吗？**
A: 可以。使用"批量操作"对所有用户统一编辑，或在用户管理标签逐个点击编辑。

**Q: 数据导出后怎么用？**
A: CSV文件可用Excel或其他表格软件打开，便于数据分析或备份。

---

## 键盘快捷键（GUI）

- **Tab** - 切换标签页
- **Enter** - 确认操作（对话框）
- **Esc** - 关闭对话框

---

更新时间：2026-02-02
