import os
import random
import time
from datetime import datetime, timedelta, time as dtime
from dotenv import load_dotenv
from telegram import Update, constants
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CommandHandler,
    ContextTypes,
    filters,
)
from src.db import DB
from src.config_loader import Config

load_dotenv()

import logging

# logger setup
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logger = logging.getLogger("cookie_chat_bot")
# suppress HTTP/urllib3 logs
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)


def _midnight_range_for_yesterday():
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday = today - timedelta(days=1)
    return int(yesterday.timestamp()), int(today.timestamp())


class CatBot:
    def __init__(
        self,
        token: str = None,
        config_path: str | None = None,
        db_path: str | None = None,
    ):
        token = token or os.getenv("BOT_TOKEN")
        if not token:
            raise RuntimeError("BOT_TOKEN is required in environment or passed")
        self.cfg = Config(config_path or "config/config.toml")
        self.db = DB(db_path or "data/bot.db")
        self.app = ApplicationBuilder().token(token).build()
        self.app.add_handler(
            MessageHandler(filters.ALL & ~filters.COMMAND, self.on_message)
        )
        # 命令处理
        self.app.add_handler(CommandHandler("start", self.cmd_start))
        self.app.add_handler(CommandHandler("help", self.cmd_help))
        self.app.add_handler(CommandHandler("ping", self.cmd_ping))
        self.app.add_handler(CommandHandler("myinfo", self.cmd_myinfo))
        self.app.add_handler(CommandHandler("leaderboard", self.cmd_leaderboard))
        self.app.add_handler(
            CommandHandler("yesterday_report", self.cmd_yesterday_report)
        )
        # schedule daily job at 00:00 local
        self.app.job_queue.run_daily(
            self.daily_job, time=dtime(hour=0, minute=0, second=5)
        )
        logger.info("CatBot initialized and handlers registered")

    async def start(self):
        await self.app.initialize()
        await self.app.start()
        await self.app.updater.start_polling()

    async def stop(self):
        await self.app.stop()
        await self.app.shutdown()

    def _msg_type(self, message) -> str:
        if message.photo:
            return "photo"
        if message.sticker:
            return "sticker"
        if message.voice:
            return "voice"
        if message.text:
            return "text"
        return "other"

    async def on_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        m = update.effective_message
        if not m or not update.effective_user:
            return
        user = update.effective_user
        chat = update.effective_chat
        msg_type = self._msg_type(m)
        ts = int(m.date.timestamp())

        logger.debug(
            "Received message: user=%s chat=%s type=%s ts=%s",
            getattr(user, "id", None),
            getattr(chat, "id", None),
            msg_type,
            ts,
        )

        # ensure user record
        try:
            self.db.upsert_user(user.id, user.username, user.first_name, user.last_name)
            logger.debug("Upserted user %s (%s)", user.id, user.username)
        except Exception:
            logger.exception("Failed to upsert user %s", getattr(user, "id", None))

        # ensure chat record (store title/name when available)
        try:
            chat_title = (
                getattr(chat, "title", None) or getattr(chat, "name", None) or None
            )
            if chat_title:
                self.db.upsert_chat(chat.id, chat_title)
                logger.debug(
                    "Upserted chat %s title=%s", getattr(chat, "id", None), chat_title
                )
        except Exception:
            logger.exception("Failed to upsert chat %s", getattr(chat, "id", None))

        # compute points and daily cap
        points_map = self.cfg.get("experience", "points", default={}) or {}
        point = int(points_map.get(msg_type, points_map.get("text", 1)))
        daily_limit = int(self.cfg.get("experience", "daily_limit", default=150) or 150)

        # today's range
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start_ts = int(today_start.timestamp())
        counts = self.db.get_user_counts(user.id, start_ts=start_ts, end_ts=None)
        # compute current earned today
        earned_today = 0
        for t, cnt in counts.items():
            if t == "total":
                continue
            p = int(points_map.get(t, points_map.get("text", 1)))
            earned_today += p * cnt

        to_add = 0
        if earned_today < daily_limit:
            allowed = daily_limit - earned_today
            to_add = min(point, allowed)

        # record message and add exp
        try:
            self.db.record_message(user.id, chat.id, msg_type, ts)
            logger.debug("Recorded message for user %s in chat %s", user.id, chat.id)
        except Exception:
            logger.exception(
                "Failed to record message for user %s", getattr(user, "id", None)
            )

        if to_add > 0:
            try:
                self.db.add_exp(user.id, to_add)
                logger.info("Added %s exp to user %s", to_add, user.id)
            except Exception:
                logger.exception(
                    "Failed to add exp for user %s", getattr(user, "id", None)
                )

        # optional playful reply (喵喵语) with low probability
        if random.random() < 0.02:
            phrase = random.choice(
                self.cfg.get("phrases", "meows", default=["喵~", "喵喵～", "喵呜~"])
            )
            await m.reply_text(phrase)
            logger.debug(
                "Replied with playful phrase to user %s", getattr(user, "id", None)
            )

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /start 命令"""
        user = update.effective_user
        logger.info("Command /start requested by user %s", getattr(user, "id", None))
        activity_name = self.cfg.get("activity", "name", default="喵喵成长日记")
        activity_desc = self.cfg.get("activity", "description", default="")

        msg = f"""🎉 <b>欢迎来到 {activity_name}</b>
<b><i>{activity_desc}</i></b>

👋 你好，{user.first_name}！

📝 <b>快速开始：</b>
• 在群组中发送消息，赚取经验值
• 使用 /myinfo 查看个人成长情况
• 使用 /leaderboard 查看排行榜

💡 <b>有问题？</b>
输入 /help 查看完整命令列表
"""
        await update.effective_message.reply_html(msg)

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /help 命令"""
        user = update.effective_user
        logger.info("Command /help requested by user %s", getattr(user, "id", None))
        msg = """🐱 <b>喵喵成长日记 - 命令帮助</b>

<b>📊 个人信息</b>
/myinfo - 查看你的个人信息和成长数据
  • 昨日消息统计
  • 累计消息统计
  • 总经验值

<b>🏆 排行榜</b>
/leaderboard - 查看昨日排行榜（top 10）
/leaderboard all - 查看全部时间排行榜

<b>📈 统计报告</b>
/yesterday_report - 查看昨日统计报告
  • 昨日总消息数
  • 活跃用户排名

<b>🔧 系统命令</b>
/start - 显示欢迎信息
/help - 显示此帮助信息
/ping - 测试机器人连接状态

<b>✨ 消息获得经验：</b>
📝 文本消息: 1 点
🖼️ 图片: 3 点
🎵 语音: 3 点
🎨 贴纸: 2 点

⚠️ 每日经验有上限，珍惜每条消息！

有任何问题？联系群组管理员 👨‍💼
"""
        await update.effective_message.reply_html(msg)

    async def cmd_ping(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /ping 命令 - 测试连接"""
        user = update.effective_user
        logger.info("Command /ping requested by user %s", getattr(user, "id", None))
        msg = f"""🏓 <b>Pong!</b>

✅ 机器人在线，状态正常
⏱️ 响应时间: <i>即时</i>
🐱 系统: 喵喵成长日记

祝你成长快乐！ 🌟"""
        await update.effective_message.reply_html(msg)

    async def cmd_myinfo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        chat = update.effective_chat
        logger.info("Command /myinfo requested by user %s", getattr(user, "id", None))
        if not user:
            return
        # yesterday and total
        y_start, y_end = _midnight_range_for_yesterday()
        yesterday = self.db.get_user_counts(user.id, start_ts=y_start, end_ts=y_end)
        total = self.db.get_user_counts(user.id, start_ts=None, end_ts=None)
        total_user = self.db.conn.execute(
            "SELECT total_exp FROM users WHERE user_id = ?", (user.id,)
        ).fetchone()
        exp_total = total_user[0] if total_user else 0

        # 构建美观的消息
        txt = f"""🎯 <b>喵喵个人信息</b>

👤 <b>用户信息</b>
名字: {user.full_name}
ID: <code>{user.id}</code>

⭐ <b>总经验值: {exp_total}</b>

📊 <b>昨日统计</b>
"""
        for k, v in yesterday.items():
            if k == "total":
                txt += f"总计: <code>{v}</code>\n"
            else:
                emoji_map = {
                    "text": "📝",
                    "photo": "🖼️",
                    "voice": "🎵",
                    "sticker": "🎨",
                    "other": "📦",
                }
                emoji = emoji_map.get(k, "📌")
                txt += f"{emoji} {k}: <code>{v}</code>\n"

        txt += "\n📈 <b>累计统计</b>\n"
        for k, v in total.items():
            if k == "total":
                txt += f"总计: <code>{v}</code>\n"
            else:
                emoji_map = {
                    "text": "📝",
                    "photo": "🖼️",
                    "voice": "🎵",
                    "sticker": "🎨",
                    "other": "📦",
                }
                emoji = emoji_map.get(k, "📌")
                txt += f"{emoji} {k}: <code>{v}</code>\n"

        txt += f"\n✨ 继续加油！每天都有新惊喜！"

        await update.effective_message.reply_html(txt)

    async def cmd_leaderboard(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        args = context.args or []
        mode = args[0] if args else "daily"
        user = update.effective_user
        logger.info(
            "Command /leaderboard requested by user %s (mode=%s)",
            getattr(user, "id", None),
            mode,
        )
        chat = update.effective_chat
        if mode == "all":
            rows = self.db.get_leaderboard_with_names(
                chat.id, start_ts=None, end_ts=None, limit=10
            )
            title = "🏆 全部排行榜"
            emoji = "🎯"
        else:
            y_start, y_end = _midnight_range_for_yesterday()
            rows = self.db.get_leaderboard_with_names(
                chat.id, start_ts=y_start, end_ts=y_end, limit=10
            )
            title = "🏆 昨日排行榜"
            emoji = "🔥"

        def format_name(r):
            first = r["first_name"] or ""
            last = r["last_name"] or ""
            username = r["username"]
            name_parts = [p for p in [first, last] if p]
            name = " ".join(name_parts) if name_parts else f"ID:{r['user_id']}"
            if username:
                return f"{name} (@{username})"
            return name

        if not rows:
            msg = "📉 暂无排行榜数据"
        else:
            # 奖牌emoji
            medals = ["🥇", "🥈", "🥉"]
            lines = []
            for i, r in enumerate(rows):
                medal = medals[i] if i < 3 else f"{i+1}️⃣"
                lines.append(
                    f"{medal} {format_name(r)} — <code>{r['cnt']}</code> 条消息"
                )

            msg = f"<b>{title}</b>\n\n" + "\n".join(lines)

        await update.effective_message.reply_html(msg)

    async def cmd_yesterday_report(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        # manual trigger: report yesterday stats for this chat
        user = update.effective_user
        logger.info(
            "Command /yesterday_report requested by user %s", getattr(user, "id", None)
        )
        chat = update.effective_chat
        y_start, y_end = _midnight_range_for_yesterday()
        total = self.db.get_total_messages(start_ts=y_start, end_ts=y_end)
        rows = self.db.get_leaderboard_with_names(
            chat.id, start_ts=y_start, end_ts=y_end, limit=10
        )

        def format_name(r):
            first = r["first_name"] or ""
            last = r["last_name"] or ""
            username = r["username"]
            name_parts = [p for p in [first, last] if p]
            name = " ".join(name_parts) if name_parts else f"ID:{r['user_id']}"
            if username:
                return f"{name} (@{username})"
            return name

        if not rows:
            msg = "📰 <b>喵喵昨日日报</b>\n\n总消息数: <code>0</code>\n\n😴 昨日无活跃用户，看来大家都休息啦~"
        else:
            medals = ["🥇", "🥈", "🥉"]
            lines = []
            for i, r in enumerate(rows):
                medal = medals[i] if i < 3 else f"{i+1}️⃣"
                lines.append(
                    f"{medal} {format_name(r)} — <code>{r['cnt']}</code> 条消息"
                )

            msg = f"""📰 <b>喵喵昨日日报</b>

📊 <b>昨日总消息数</b>: <code>{total}</code>

🏆 <b>活跃用户排名</b>:
""" + "\n".join(
                lines
            )

        await update.effective_message.reply_html(msg)

    async def daily_job(self, context: ContextTypes.DEFAULT_TYPE):
        # run at 00:00, report yesterday
        y_start, y_end = _midnight_range_for_yesterday()
        total = self.db.get_total_messages(start_ts=y_start, end_ts=y_end)
        chats = self.db.get_known_chats()

        def format_name(r):
            first = r["first_name"] or ""
            last = r["last_name"] or ""
            username = r["username"]
            name_parts = [p for p in [first, last] if p]
            name = " ".join(name_parts) if name_parts else f"ID:{r['user_id']}"
            if username:
                return f"{name} (@{username})"
            return name

        for cid in chats:
            rows = self.db.get_leaderboard_with_names(
                cid, start_ts=y_start, end_ts=y_end, limit=10
            )

            if not rows:
                txt = """🌙 <b>喵喵晨间日报</b>

📊 昨日总消息数: <code>0</code>

😴 昨日无活跃用户，看来大家都休息啦~

✨ 今天继续加油！"""
            else:
                medals = ["🥇", "🥈", "🥉"]
                lines = []
                for i, r in enumerate(rows):
                    medal = medals[i] if i < 3 else f"{i+1}️⃣"
                    lines.append(f"{medal} {format_name(r)} — <code>{r['cnt']}</code>")

                txt = (
                    f"""🌙 <b>喵喵晨间日报</b>

📊 <b>昨日总消息数</b>: <code>{total}</code>

🏆 <b>活跃用户排名</b>:
"""
                    + "\n".join(lines)
                    + f"""

✨ 开启新的一天，继续成长吧！"""
                )

            try:
                await context.bot.send_message(cid, txt, parse_mode="HTML")
                logger.info("Sent daily report to chat %s", cid)
            except Exception:
                logger.exception("Failed to send daily report to chat %s", cid)
                continue
