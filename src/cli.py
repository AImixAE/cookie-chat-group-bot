import click
from rich.table import Table
from rich.console import Console
from src.db import DB
from src.config_loader import Config
import time

console = Console()


def _format_name(user):
    """Format user display name from user record"""
    if not user:
        return "Unknown"

    # sqlite3.Row doesn't implement .get, support dict-like and Row
    def _get_field(obj, key, default=""):
        if not obj:
            return default
        if isinstance(obj, dict):
            return obj.get(key, default) or default
        try:
            val = obj[key]
            return val or default
        except Exception:
            if hasattr(obj, "get"):
                try:
                    return obj.get(key, default) or default
                except Exception:
                    return default
            return default

    username = _get_field(user, "username")
    first = _get_field(user, "first_name")
    last = _get_field(user, "last_name")
    name_parts = [p for p in [first, last] if p]
    name = " ".join(name_parts) if name_parts else "NoName"
    if username:
        return f"{name} (@{username})"
    return name


@click.group()
def cli():
    """管理 bot 数据库与统计"""


@cli.command()
def users():
    """列出所有用户及其经验"""
    db = DB()
    rows = db.get_all_users()
    table = Table("user_id", "username", "name", "exp")
    for r in rows:
        display_name = _format_name(dict(r))

        # r may be sqlite3.Row
        def _get_row(k, default=""):
            if isinstance(r, dict):
                return r.get(k, default) or default
            try:
                return r[k] or default
            except Exception:
                if hasattr(r, "get"):
                    try:
                        return r.get(k, default) or default
                    except Exception:
                        return default
                return default

        table.add_row(
            str(r["user_id"]),
            r["username"] or "",
            _get_row("first_name", "") or "",
            str(r["total_exp"] or 0),
        )
    console.print(table)


@cli.command()
@click.argument("user_id", type=int)
def user(user_id):
    """显示单个用户详细信息"""
    db = DB()
    u = db.get_user_by_id(user_id)
    if not u:
        console.print(f"[red]未找到用户 {user_id}[/red]")
        return

    # Format user info
    console.print(f"\n[bold]用户信息[/bold]")
    console.print(f"  ID: {u['user_id']}")
    console.print(f"  用户名: {u['username'] or 'N/A'}")
    console.print(f"  名字: {u['first_name'] or 'N/A'}")
    console.print(f"  姓氏: {u['last_name'] or 'N/A'}")
    console.print(f"  总经验: {u['total_exp'] or 0}")

    # Yesterday and total stats
    # compute timestamps for today and yesterday
    now_ts = int(time.time())
    today_start = int((now_ts) // 86400 * 86400)
    yesterday_start = today_start - 86400
    yesterday_end = today_start

    today = db.get_user_counts(user_id, start_ts=today_start, end_ts=now_ts)
    yesterday = db.get_user_counts(
        user_id, start_ts=yesterday_start, end_ts=yesterday_end
    )
    total = db.get_user_counts(user_id)

    # Present per-message-type table with today, yesterday, cumulative and a total row
    console.print(f"\n[bold]消息类型统计[/bold]")
    table = Table("消息类型", "今日", "昨日", "累计")
    msg_types = set(today.keys()) | set(yesterday.keys()) | set(total.keys())
    msg_types.discard("total")
    for mt in sorted(msg_types):
        table.add_row(
            str(mt),
            str(today.get(mt, 0)),
            str(yesterday.get(mt, 0)),
            str(total.get(mt, 0)),
        )

    # total row
    table.add_row(
        "总计",
        str(today.get("total", 0)),
        str(yesterday.get("total", 0)),
        str(total.get("total", 0)),
    )
    console.print(table)


@cli.command()
@click.argument("chat_id", type=int)
@click.option(
    "--period",
    default="yesterday",
    type=click.Choice(["yesterday", "all"]),
    help="统计周期",
)
@click.option(
    "--sort-by",
    default="messages",
    type=click.Choice(["messages", "exp"]),
    help="排序方式 (messages=按消息数, exp=按当前经验)",
)
def leaderboard(chat_id, period, sort_by):
    """显示排行榜（带用户名）"""
    chat_id = chat_id * -1

    db = DB()
    if period == "all":
        rows = db.get_leaderboard_with_names(
            chat_id, start_ts=None, end_ts=None, limit=10
        )
        title = "全部排行榜"
    else:
        y_start = int((time.time() - 86400) // 86400 * 86400)
        y_end = y_start + 86400
        rows = db.get_leaderboard_with_names(
            chat_id, start_ts=y_start, end_ts=y_end, limit=10
        )
        title = "昨日排行榜"

    if not rows:
        console.print(f"[yellow]{title}: 暂无数据[/yellow]")
        return

    # optionally sort by experience
    rows_list = list(rows)
    if sort_by == "exp":
        rows_list.sort(key=lambda x: (x["total_exp"] or 0), reverse=True)
    else:
        rows_list.sort(key=lambda x: (x["cnt"] or 0), reverse=True)

    table = Table("排名", "用户", "消息数", "经验")
    for i, r in enumerate(rows_list, 1):
        name_display = _format_name(dict(r))
        exp_val = r["total_exp"] if r and "total_exp" in r.keys() else 0
        table.add_row(str(i), name_display, str(r["cnt"]), str(exp_val))

    console.print(f"\n[bold]{title}[/bold]")
    console.print(table)


@cli.command()
@click.argument("chat_id", type=int)
@click.option(
    "--sort-by",
    default="messages",
    type=click.Choice(["messages", "exp"]),
    help="排序方式 (messages=按消息数, exp=按当前经验)",
)
def yesterday_report(chat_id, sort_by):
    """打印指定 chat 的昨日统计"""
    db = DB()
    y_start = int((time.time() - 86400) // 86400 * 86400)
    y_end = y_start + 86400
    total = db.get_total_messages(start_ts=y_start, end_ts=y_end)
    rows = db.get_leaderboard_with_names(
        chat_id, start_ts=y_start, end_ts=y_end, limit=10
    )

    console.print(f"[bold]昨日消息总数: {total}[/bold]")
    if rows:
        # show experience column and sort by messages by default
        rows_list = list(rows)
        if sort_by == "exp":
            rows_list.sort(key=lambda x: (x["total_exp"] or 0), reverse=True)
        else:
            rows_list.sort(key=lambda x: (x["cnt"] or 0), reverse=True)
        table = Table("排名", "用户", "消息数", "经验")
        for i, r in enumerate(rows_list, 1):
            name_display = _format_name(dict(r))
            exp_val = r["total_exp"] if r and "total_exp" in r.keys() else 0
            table.add_row(str(i), name_display, str(r["cnt"]), str(exp_val))
        console.print(table)
    else:
        console.print("[yellow]无活跃用户[/yellow]")


@cli.command()
def chats():
    """列出所有已记录的聊天 ID"""
    db = DB()
    rows = db.get_chats_info()
    if rows:
        table = Table("chat_id", "名称", "消息数", "最近活动(UTC)")
        for r in rows:
            chat_id = r[0]
            cnt = r[1] or 0
            last_ts = r[2]
            title = r[3] or ""
            last_str = (
                time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(last_ts))
                if last_ts
                else "-"
            )
            table.add_row(str(chat_id), title, str(cnt), last_str)
        console.print(table)
    else:
        console.print("[yellow]暂无聊天记录[/yellow]")


@cli.command()
@click.argument("user_id", type=int)
@click.argument("delta", type=int)
def add_exp(user_id, delta):
    """增加用户经验（负数表示减少）"""
    db = DB()
    user = db.get_user_by_id(user_id)
    if not user:
        console.print(f"[red]未找到用户 {user_id}[/red]")
        return

    old_exp = user["total_exp"] or 0
    new_exp = max(0, old_exp + delta)
    db.set_user_exp(user_id, new_exp)

    name_display = _format_name(dict(user))
    console.print(f"[green]✓ 已更新用户 {name_display}[/green]")
    console.print(f"  旧经验: {old_exp}")
    console.print(f"  变化: {delta:+d}")
    console.print(f"  新经验: {new_exp}")


@cli.command()
@click.argument("user_id", type=int)
@click.argument("exp", type=int)
def set_exp(user_id, exp):
    """设置用户经验值"""
    db = DB()
    user = db.get_user_by_id(user_id)
    if not user:
        console.print(f"[red]未找到用户 {user_id}[/red]")
        return

    old_exp = user["total_exp"] or 0
    db.set_user_exp(user_id, max(0, exp))

    name_display = _format_name(dict(user))
    console.print(f"[green]✓ 已更新用户 {name_display}[/green]")
    console.print(f"  旧经验: {old_exp}")
    console.print(f"  新经验: {max(0, exp)}")


@cli.command()
@click.argument("user_id", type=int)
@click.confirmation_option(prompt="确定删除该用户及其所有记录吗？")
def delete_user(user_id):
    """删除用户及其消息记录"""
    db = DB()
    user = db.get_user_by_id(user_id)
    if not user:
        console.print(f"[red]未找到用户 {user_id}[/red]")
        return

    name_display = _format_name(dict(user))
    db.delete_user(user_id)
    # Also delete messages
    db.conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
    db.conn.commit()

    console.print(f"[green]✓ 已删除用户 {name_display} 及其记录[/green]")


if __name__ == "__main__":
    cli()
