import sqlite3
from pathlib import Path
from typing import Optional, Any
import time


class DB:
    def __init__(self, db_path: str | Path = "data/bot.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        cur = self.conn.cursor()
        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            total_exp INTEGER DEFAULT 0
        )
        """
        )

        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            chat_id INTEGER,
            msg_type TEXT,
            ts INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(user_id)
        )
        """
        )

        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS chats (
            chat_id INTEGER PRIMARY KEY,
            title TEXT
        )
        """
        )

        self.conn.commit()

    def close(self):
        self.conn.close()

    # CRUD for users
    def upsert_user(
        self,
        user_id: int,
        username: Optional[str],
        first_name: Optional[str],
        last_name: Optional[str],
    ):
        cur = self.conn.cursor()
        cur.execute(
            """
        INSERT INTO users(user_id, username, first_name, last_name)
        VALUES(?,?,?,?)
        ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name, last_name=excluded.last_name
        """,
            (user_id, username, first_name, last_name),
        )
        self.conn.commit()

    def set_user_exp(self, user_id: int, exp: int):
        cur = self.conn.cursor()
        cur.execute("UPDATE users SET total_exp = ? WHERE user_id = ?", (exp, user_id))
        self.conn.commit()

    def add_exp(self, user_id: int, delta: int):
        cur = self.conn.cursor()
        cur.execute(
            "UPDATE users SET total_exp = COALESCE(total_exp,0) + ? WHERE user_id = ?",
            (delta, user_id),
        )
        if cur.rowcount == 0:
            # create user placeholder
            cur.execute(
                "INSERT INTO users(user_id, total_exp) VALUES(?,?)", (user_id, delta)
            )
        self.conn.commit()

    def delete_user(self, user_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        self.conn.commit()

    # messages
    def record_message(
        self, user_id: int, chat_id: int, msg_type: str, ts: Optional[int] = None
    ):
        if ts is None:
            ts = int(time.time())
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO messages(user_id, chat_id, msg_type, ts) VALUES(?,?,?,?)",
            (user_id, chat_id, msg_type, ts),
        )
        self.conn.commit()

    def get_user_counts(
        self, user_id: int, start_ts: Optional[int] = None, end_ts: Optional[int] = None
    ) -> dict[str, Any]:
        q = "SELECT msg_type, COUNT(*) as cnt FROM messages WHERE user_id = ?"
        params = [user_id]
        if start_ts is not None:
            q += " AND ts >= ?"
            params.append(start_ts)
        if end_ts is not None:
            q += " AND ts < ?"
            params.append(end_ts)
        q += " GROUP BY msg_type"
        cur = self.conn.cursor()
        cur.execute(q, params)
        rows = cur.fetchall()
        res = {r["msg_type"]: r["cnt"] for r in rows}
        # total messages
        cur.execute(
            "SELECT COUNT(*) as total FROM messages WHERE user_id = ?"
            + (" AND ts >= ?" if start_ts is not None else "")
            + (" AND ts < ?" if end_ts is not None else ""),
            params,
        )
        total = cur.fetchone()[0]
        res["total"] = total
        return res

    def get_leaderboard(
        self,
        chat_id: int,
        start_ts: Optional[int] = None,
        end_ts: Optional[int] = None,
        limit: int = 10,
    ):
        q = "SELECT user_id, COUNT(*) as cnt FROM messages WHERE chat_id = ?"
        params = [chat_id]
        if start_ts is not None:
            q += " AND ts >= ?"
            params.append(start_ts)
        if end_ts is not None:
            q += " AND ts < ?"
            params.append(end_ts)
        q += " GROUP BY user_id ORDER BY cnt DESC LIMIT ?"
        params.append(limit)
        cur = self.conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()

    def get_total_messages(
        self, start_ts: Optional[int] = None, end_ts: Optional[int] = None
    ) -> int:
        q = "SELECT COUNT(*) FROM messages"
        params = []
        if start_ts is not None or end_ts is not None:
            q += " WHERE"
            parts = []
            if start_ts is not None:
                parts.append(" ts >= ?")
                params.append(start_ts)
            if end_ts is not None:
                parts.append(" ts < ?")
                params.append(end_ts)
            q += " AND".join(parts)
        cur = self.conn.cursor()
        cur.execute(q, params)
        return cur.fetchone()[0]

    def get_known_chats(self):
        cur = self.conn.cursor()
        cur.execute("SELECT DISTINCT chat_id FROM messages")
        return [r[0] for r in cur.fetchall()]

    def get_chats_info(self):
        """Return list of rows: (chat_id, message_count, last_ts, title)"""
        cur = self.conn.cursor()
        cur.execute(
            """
        SELECT m.chat_id, COUNT(*) as cnt, MAX(m.ts) as last_ts, c.title
        FROM messages m
        LEFT JOIN chats c ON m.chat_id = c.chat_id
        GROUP BY m.chat_id
        """
        )
        return cur.fetchall()

    def upsert_chat(self, chat_id: int, title: str | None):
        cur = self.conn.cursor()
        cur.execute(
            """
        INSERT INTO chats(chat_id, title) VALUES(?,?)
        ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title
        """,
            (chat_id, title),
        )
        self.conn.commit()

    def clear_database(self):
        """Clear the database file and recreate schema. Use with confirmation."""
        import time

        # Close the current connection
        try:
            if self.conn:
                self.conn.close()
            # Add a small delay to ensure file is released on Windows
            time.sleep(0.1)
        except Exception as e:
            print(f"Failed to close connection: {e}")

        # Delete the database file
        if self.db_path.exists():
            try:
                self.db_path.unlink()
                print(f"Database file deleted: {self.db_path}")
            except Exception as e:
                print(f"Failed to delete database file: {e}")
                raise RuntimeError(f"无法删除数据库文件: {e}")

        # Recreate connection and schema
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()
        print("Database recreated with new schema")

    def get_user_by_id(self, user_id: int):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return cur.fetchone()

    def get_all_users(self):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM users ORDER BY total_exp DESC")
        return cur.fetchall()

    def get_leaderboard_with_names(
        self,
        chat_id: int,
        start_ts: Optional[int] = None,
        end_ts: Optional[int] = None,
        limit: int = 10,
    ):
        q = """
        SELECT m.user_id, COUNT(*) as cnt, u.username, u.first_name, u.last_name, u.total_exp
        FROM messages m
        LEFT JOIN users u ON m.user_id = u.user_id
        WHERE m.chat_id = ?
        """
        params = [chat_id]
        if start_ts is not None:
            q += " AND m.ts >= ?"
            params.append(start_ts)
        if end_ts is not None:
            q += " AND m.ts < ?"
            params.append(end_ts)
        q += " GROUP BY m.user_id ORDER BY cnt DESC LIMIT ?"
        params.append(limit)
        cur = self.conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()
