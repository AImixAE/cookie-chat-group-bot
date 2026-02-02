import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QLineEdit,
    QSpinBox,
    QLabel,
    QComboBox,
    QMessageBox,
    QDialog,
    QFormLayout,
    QHeaderView,
    QGroupBox,
    QDateEdit,
)
from PySide6.QtCore import Qt, QDate, QTimer
from PySide6.QtGui import QFont, QColor, QIcon

from src.db import DB
from src.config_loader import Config


def _get_field(obj, key, default=""):
    """Safely get field from dict-like or sqlite3.Row objects."""
    if not obj:
        return default
    # dict-like
    if isinstance(obj, dict):
        return obj.get(key, default) or default
    # try index access (sqlite3.Row supports this)
    try:
        val = obj[key]
        return val or default
    except Exception:
        # fallback to .get if available
        if hasattr(obj, "get"):
            try:
                return obj.get(key, default) or default
            except Exception:
                return default
        return default


def _format_name(user):
    """Format user display name from user record"""
    if not user:
        return "Unknown"
    username = _get_field(user, "username", "")
    first = _get_field(user, "first_name", "")
    last = _get_field(user, "last_name", "")
    name_parts = [p for p in [first, last] if p]
    name = " ".join(name_parts) if name_parts else "NoName"
    if username:
        return f"{name} (@{username})"
    return name


class UserDialog(QDialog):
    """Dialog to add/edit user experience"""

    def __init__(self, parent=None, user_id=None, current_exp=0):
        super().__init__(parent)
        self.user_id = user_id
        self.current_exp = current_exp
        self.result_exp = None

        self.setWindowTitle(f"编辑用户经验")
        self.setModal(True)
        self.setGeometry(200, 200, 300, 150)

        layout = QFormLayout()

        layout.addRow("用户ID:", QLabel(str(user_id)))
        layout.addRow("当前经验:", QLabel(str(current_exp)))

        self.operation = QComboBox()
        self.operation.addItems(["增加", "减少", "设置"])
        layout.addRow("操作:", self.operation)

        self.value = QSpinBox()
        self.value.setMinimum(0)
        self.value.setMaximum(10000)
        layout.addRow("数值:", self.value)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        cancel_btn = QPushButton("取消")
        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addRow("", btn_layout)

        self.setLayout(layout)

    def get_result(self):
        if self.result() == QDialog.Accepted:
            op = self.operation.currentText()
            val = self.value.value()
            if op == "增加":
                return self.current_exp + val
            elif op == "减少":
                return max(0, self.current_exp - val)
            else:  # 设置
                return val
        return None


class BotGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DB()
        self.cfg = Config()

        self.setWindowTitle("喵喵成长日记 - 管理工具")
        self.setGeometry(100, 100, 1200, 700)

        # 创建中心widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 主布局
        main_layout = QVBoxLayout(central_widget)

        # 标题
        title = QLabel("🐱 喵喵成长日记 - 数据管理系统")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        main_layout.addWidget(title)

        # 创建标签页
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # 用户管理标签页
        self.tabs.addTab(self._create_users_tab(), "👥 用户管理")

        # 排行榜标签页
        self.tabs.addTab(self._create_leaderboard_tab(), "🏆 排行榜")

        # 统计标签页
        self.tabs.addTab(self._create_stats_tab(), "📊 统计")

        # 高级功能标签页
        self.tabs.addTab(self._create_advanced_tab(), "⚙️ 高级")

        # 刷新定时器
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_current_tab)
        self.refresh_timer.start(5000)  # 每5秒刷新一次

    def _create_users_tab(self):
        """创建用户管理标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 搜索行
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("搜索用户:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入用户ID或名字...")
        self.search_input.textChanged.connect(self.refresh_users_table)
        search_layout.addWidget(self.search_input)

        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self.refresh_users_table)
        search_layout.addWidget(refresh_btn)

        layout.addLayout(search_layout)

        # 用户表
        self.users_table = QTableWidget()
        self.users_table.setColumnCount(6)
        self.users_table.setHorizontalHeaderLabels(
            ["ID", "用户名", "名字", "经验", "操作", "删除"]
        )
        self.users_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.users_table)

        self.refresh_users_table()

        return widget

    def _create_leaderboard_tab(self):
        """创建排行榜标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 过滤选项
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("聊天ID:"))
        self.chat_id_input = QLineEdit()
        self.chat_id_input.setPlaceholderText("输入聊天ID")
        filter_layout.addWidget(self.chat_id_input)

        filter_layout.addWidget(QLabel("时间范围:"))
        self.period_combo = QComboBox()
        self.period_combo.addItems(["昨日", "今日", "全部"])
        filter_layout.addWidget(self.period_combo)

        refresh_btn = QPushButton("刷新排行榜")
        refresh_btn.clicked.connect(self.refresh_leaderboard)
        filter_layout.addWidget(refresh_btn)

        layout.addLayout(filter_layout)

        # 排行榜表
        self.leaderboard_table = QTableWidget()
        self.leaderboard_table.setColumnCount(4)
        self.leaderboard_table.setHorizontalHeaderLabels(
            ["排名", "用户名", "消息数", "经验值"]
        )
        self.leaderboard_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        layout.addWidget(self.leaderboard_table)

        # 统计摘要
        summary_layout = QHBoxLayout()
        summary_layout.addWidget(QLabel("统计信息:"))
        self.summary_label = QLabel("")
        summary_layout.addWidget(self.summary_label)
        layout.addLayout(summary_layout)

        return widget

    def _create_stats_tab(self):
        """创建统计标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 用户详情查询
        detail_layout = QHBoxLayout()
        detail_layout.addWidget(QLabel("查询用户ID:"))
        self.detail_user_id = QLineEdit()
        self.detail_user_id.setPlaceholderText("输入用户ID")
        detail_layout.addWidget(self.detail_user_id)

        detail_btn = QPushButton("查询")
        detail_btn.clicked.connect(self.show_user_detail)
        detail_layout.addWidget(detail_btn)

        layout.addLayout(detail_layout)

        # 详情显示及操作
        detail_info_layout = QHBoxLayout()
        self.detail_text = QLineEdit()
        self.detail_text.setReadOnly(True)
        detail_info_layout.addWidget(self.detail_text)

        detail_edit_btn = QPushButton("编辑经验")
        detail_edit_btn.clicked.connect(self.edit_detail_user_exp)
        detail_info_layout.addWidget(detail_edit_btn)

        layout.addLayout(detail_info_layout)

        # 消息统计表
        stats_group = QGroupBox("消息统计 (按类型)")
        stats_layout = QVBoxLayout()

        self.stats_table = QTableWidget()
        self.stats_table.setColumnCount(4)
        self.stats_table.setHorizontalHeaderLabels(["消息类型", "今日", "昨日", "累计"])
        self.stats_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        stats_layout.addWidget(self.stats_table)
        stats_group.setLayout(stats_layout)

        layout.addWidget(stats_group)

        return widget

    def _create_advanced_tab(self):
        """创建高级功能标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 快速编辑用户经验
        quick_edit_group = QGroupBox("快速编辑用户经验")
        quick_edit_layout = QVBoxLayout()

        quick_input_layout = QHBoxLayout()
        quick_input_layout.addWidget(QLabel("用户ID:"))
        self.quick_edit_user_id = QLineEdit()
        self.quick_edit_user_id.setPlaceholderText("输入用户ID")
        quick_input_layout.addWidget(self.quick_edit_user_id)

        quick_input_layout.addWidget(QLabel("操作:"))
        self.quick_edit_op = QComboBox()
        self.quick_edit_op.addItems(["增加", "减少", "设置"])
        quick_input_layout.addWidget(self.quick_edit_op)

        quick_input_layout.addWidget(QLabel("数值:"))
        self.quick_edit_value = QSpinBox()
        self.quick_edit_value.setMinimum(0)
        self.quick_edit_value.setMaximum(10000)
        quick_input_layout.addWidget(self.quick_edit_value)

        quick_edit_layout.addLayout(quick_input_layout)

        quick_edit_btn = QPushButton("执行")
        quick_edit_btn.clicked.connect(self.quick_edit_user)
        quick_edit_layout.addWidget(quick_edit_btn)

        quick_edit_group.setLayout(quick_edit_layout)
        layout.addWidget(quick_edit_group)

        # 批量操作
        batch_group = QGroupBox("批量操作")
        batch_layout = QVBoxLayout()

        batch_op_layout = QHBoxLayout()
        batch_op_layout.addWidget(QLabel("操作:"))
        self.batch_op = QComboBox()
        self.batch_op.addItems(["增加经验", "减少经验", "设置经验"])
        batch_op_layout.addWidget(self.batch_op)

        batch_op_layout.addWidget(QLabel("值:"))
        self.batch_value = QSpinBox()
        self.batch_value.setMinimum(0)
        self.batch_value.setMaximum(10000)
        batch_op_layout.addWidget(self.batch_value)

        batch_layout.addLayout(batch_op_layout)

        batch_btn = QPushButton("执行 (应用于所有用户)")
        batch_btn.clicked.connect(self.batch_operation)
        batch_layout.addWidget(batch_btn)

        batch_group.setLayout(batch_layout)
        layout.addWidget(batch_group)

        # 数据导出
        export_group = QGroupBox("数据导出")
        export_layout = QVBoxLayout()

        export_btn = QPushButton("导出为CSV")
        export_btn.clicked.connect(self.export_to_csv)
        export_layout.addWidget(export_btn)

        export_group.setLayout(export_layout)
        layout.addWidget(export_group)

        # 数据库信息
        info_group = QGroupBox("数据库信息")
        info_layout = QVBoxLayout()

        refresh_info_btn = QPushButton("刷新")
        refresh_info_btn.clicked.connect(self.refresh_db_info)

        self.db_info_label = QLabel("")
        info_layout.addWidget(self.db_info_label)
        info_layout.addWidget(refresh_info_btn)

        # 群组列表
        chats_btn_layout = QHBoxLayout()
        list_chats_btn = QPushButton("列出群组")
        list_chats_btn.clicked.connect(self.refresh_chats_list)
        clear_db_btn = QPushButton("清空数据库")
        clear_db_btn.clicked.connect(self.clear_database_ui)
        chats_btn_layout.addWidget(list_chats_btn)
        chats_btn_layout.addWidget(clear_db_btn)
        info_layout.addLayout(chats_btn_layout)

        self.chats_table = QTableWidget()
        self.chats_table.setColumnCount(4)
        self.chats_table.setHorizontalHeaderLabels(
            ["chat_id", "名称", "消息数", "最近活动(UTC)"]
        )
        self.chats_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        info_layout.addWidget(self.chats_table)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        layout.addStretch()

        self.refresh_db_info()

        return widget

    def refresh_users_table(self):
        """刷新用户表"""
        search_text = self.search_input.text().lower()
        rows = self.db.get_all_users()

        self.users_table.setRowCount(0)

        for row_data in rows:
            if (
                search_text
                and search_text not in str(row_data["user_id"]).lower()
                and (row_data["first_name"] or "").lower().find(search_text) == -1
            ):
                continue

            row = self.users_table.rowCount()
            self.users_table.insertRow(row)

            # ID
            self.users_table.setItem(row, 0, QTableWidgetItem(str(row_data["user_id"])))

            # 用户名
            self.users_table.setItem(
                row, 1, QTableWidgetItem(row_data["username"] or "")
            )

            # 名字
            name = (
                f"{row_data['first_name'] or ''} {row_data['last_name'] or ''}".strip()
            )
            self.users_table.setItem(row, 2, QTableWidgetItem(name))

            # 经验
            self.users_table.setItem(
                row, 3, QTableWidgetItem(str(row_data["total_exp"] or 0))
            )

            # 操作按钮
            edit_btn = QPushButton("编辑")
            user_id = row_data["user_id"]
            edit_btn.clicked.connect(
                lambda checked, uid=user_id, exp=row_data[
                    "total_exp"
                ] or 0: self.edit_user_exp(uid, exp)
            )
            self.users_table.setCellWidget(row, 4, edit_btn)

            # 删除按钮
            del_btn = QPushButton("删除")
            del_btn.clicked.connect(
                lambda checked, uid=user_id, name=_format_name(
                    row_data
                ): self.delete_user(uid, name)
            )
            self.users_table.setCellWidget(row, 5, del_btn)

    def edit_user_exp(self, user_id, current_exp):
        """编辑用户经验"""
        dialog = UserDialog(self, user_id, current_exp)
        if dialog.exec() == QDialog.Accepted:
            new_exp = dialog.get_result()
            if new_exp is not None:
                self.db.set_user_exp(user_id, new_exp)
                self.refresh_users_table()
                QMessageBox.information(
                    self, "成功", f"已更新用户 {user_id} 的经验为 {new_exp}"
                )

    def delete_user(self, user_id, name):
        """删除用户"""
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除用户 {name} 及其所有记录吗？",
            QMessageBox.Yes | QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            self.db.delete_user(user_id)
            self.db.conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
            self.db.conn.commit()
            self.refresh_users_table()
            QMessageBox.information(self, "成功", f"已删除用户 {name}")

    def refresh_leaderboard(self):
        """刷新排行榜"""
        chat_id_str = self.chat_id_input.text().strip()
        if not chat_id_str:
            QMessageBox.warning(self, "错误", "请输入聊天ID")
            return

        try:
            chat_id = int(chat_id_str)
        except ValueError:
            QMessageBox.warning(self, "错误", "聊天ID必须是数字")
            return

        period = self.period_combo.currentText()

        if period == "昨日":
            now = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            y_start = int((now - timedelta(days=1)).timestamp())
            y_end = int(now.timestamp())
        elif period == "今日":
            now = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            y_start = int(now.timestamp())
            y_end = None
        else:  # 全部
            y_start = None
            y_end = None

        rows = self.db.get_leaderboard_with_names(
            chat_id, start_ts=y_start, end_ts=y_end, limit=20
        )

        self.leaderboard_table.setRowCount(0)

        for idx, row_data in enumerate(rows, 1):
            row = self.leaderboard_table.rowCount()
            self.leaderboard_table.insertRow(row)

            # 排名
            self.leaderboard_table.setItem(row, 0, QTableWidgetItem(str(idx)))

            # 用户名
            name_display = _format_name(dict(row_data))
            self.leaderboard_table.setItem(row, 1, QTableWidgetItem(name_display))

            # 消息数
            self.leaderboard_table.setItem(
                row, 2, QTableWidgetItem(str(row_data["cnt"]))
            )

            # 经验值（从用户表查询）
            user = self.db.get_user_by_id(row_data["user_id"])
            exp = user["total_exp"] if user else 0
            self.leaderboard_table.setItem(row, 3, QTableWidgetItem(str(exp)))

        # 更新摘要
        total = self.db.get_total_messages(start_ts=y_start, end_ts=y_end)
        self.summary_label.setText(f"总消息数: {total} | 活跃用户: {len(rows)}")

    def show_user_detail(self):
        """显示用户详情"""
        user_id_str = self.detail_user_id.text().strip()
        if not user_id_str:
            QMessageBox.warning(self, "错误", "请输入用户ID")
            return

        try:
            user_id = int(user_id_str)
        except ValueError:
            QMessageBox.warning(self, "错误", "用户ID必须是数字")
            return

        user = self.db.get_user_by_id(user_id)
        if not user:
            QMessageBox.warning(self, "错误", f"未找到用户 {user_id}")
            return

        # 保存当前用户信息以供编辑使用
        self.current_detail_user_id = user_id
        self.current_detail_user = user

        # 获取统计
        now_midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_start = int(now_midnight.timestamp())
        today_end = int(time.time())

        yesterday_start = int((now_midnight - timedelta(days=1)).timestamp())
        yesterday_end = int(now_midnight.timestamp())

        today_stats = self.db.get_user_counts(
            user_id, start_ts=today_start, end_ts=today_end
        )
        yesterday_stats = self.db.get_user_counts(
            user_id, start_ts=yesterday_start, end_ts=yesterday_end
        )
        total_stats = self.db.get_user_counts(user_id)

        # 填充表
        self.stats_table.setRowCount(0)

        msg_types = (
            set(today_stats.keys())
            | set(yesterday_stats.keys())
            | set(total_stats.keys())
        )
        msg_types.discard("total")

        for msg_type in sorted(msg_types):
            row = self.stats_table.rowCount()
            self.stats_table.insertRow(row)

            self.stats_table.setItem(row, 0, QTableWidgetItem(msg_type))
            self.stats_table.setItem(
                row, 1, QTableWidgetItem(str(today_stats.get(msg_type, 0)))
            )
            self.stats_table.setItem(
                row, 2, QTableWidgetItem(str(yesterday_stats.get(msg_type, 0)))
            )
            self.stats_table.setItem(
                row, 3, QTableWidgetItem(str(total_stats.get(msg_type, 0)))
            )

        # 总计行
        row = self.stats_table.rowCount()
        self.stats_table.insertRow(row)
        self.stats_table.setItem(row, 0, QTableWidgetItem("总计"))
        self.stats_table.setItem(
            row, 1, QTableWidgetItem(str(today_stats.get("total", 0)))
        )
        self.stats_table.setItem(
            row, 2, QTableWidgetItem(str(yesterday_stats.get("total", 0)))
        )
        self.stats_table.setItem(
            row, 3, QTableWidgetItem(str(total_stats.get("total", 0)))
        )

        # 显示用户信息
        name_display = _format_name(dict(user))
        info_text = f"用户: {name_display} | 总经验: {user['total_exp'] or 0}"
        self.detail_text.setText(info_text)

    def edit_detail_user_exp(self):
        """从统计页面编辑当前用户的经验"""
        if not hasattr(self, "current_detail_user_id"):
            QMessageBox.warning(self, "错误", "请先查询用户")
            return

        current_exp = _get_field(self.current_detail_user, "total_exp", 0) or 0
        self.edit_user_exp(self.current_detail_user_id, current_exp)
        # 刷新统计显示
        self.show_user_detail()

    def quick_edit_user(self):
        """快速编辑用户经验（从高级标签页）"""
        user_id_str = self.quick_edit_user_id.text().strip()
        if not user_id_str:
            QMessageBox.warning(self, "错误", "请输入用户ID")
            return

        try:
            user_id = int(user_id_str)
        except ValueError:
            QMessageBox.warning(self, "错误", "用户ID必须是数字")
            return

        user = self.db.get_user_by_id(user_id)
        if not user:
            QMessageBox.warning(self, "错误", f"未找到用户 {user_id}")
            return

        op = self.quick_edit_op.currentText()
        value = self.quick_edit_value.value()
        current_exp = _get_field(user, "total_exp", 0) or 0

        if op == "增加":
            new_exp = current_exp + value
        elif op == "减少":
            new_exp = max(0, current_exp - value)
        else:  # 设置
            new_exp = value

        self.db.set_user_exp(user_id, new_exp)

        name_display = _format_name(dict(user))
        QMessageBox.information(
            self,
            "成功",
            f"已更新用户 {name_display}\n旧经验: {current_exp}\n新经验: {new_exp}",
        )

        # 清空输入
        self.quick_edit_user_id.clear()
        self.quick_edit_value.setValue(0)

        # 刷新用户列表和统计
        self.refresh_users_table()

    def batch_operation(self):
        """批量操作"""
        op = self.batch_op.currentText()
        value = self.batch_value.value()

        reply = QMessageBox.question(
            self,
            "确认操作",
            f"确定要对所有用户执行操作: {op} {value}?",
            QMessageBox.Yes | QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            users = self.db.get_all_users()
            for user in users:
                uid = user["user_id"]
                current = user["total_exp"] or 0

                if op == "增加经验":
                    new_exp = current + value
                elif op == "减少经验":
                    new_exp = max(0, current - value)
                else:  # 设置
                    new_exp = value

                self.db.set_user_exp(uid, new_exp)

            self.refresh_users_table()
            QMessageBox.information(self, "成功", f"已对 {len(users)} 个用户执行操作")

    def export_to_csv(self):
        """导出为CSV"""
        import csv

        csv_path = Path("data/users_export.csv")
        csv_path.parent.mkdir(exist_ok=True)

        users = self.db.get_all_users()

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["用户ID", "用户名", "名字", "姓氏", "总经验"])

            for user in users:
                writer.writerow(
                    [
                        user["user_id"],
                        user["username"] or "",
                        user["first_name"] or "",
                        user["last_name"] or "",
                        user["total_exp"] or 0,
                    ]
                )

        QMessageBox.information(self, "成功", f"已导出数据到 {csv_path}")

    def refresh_db_info(self):
        """刷新数据库信息"""
        users_count = len(self.db.get_all_users())
        chats = self.db.get_known_chats()
        chats_count = len(chats)

        cur = self.db.conn.execute("SELECT COUNT(*) FROM messages")
        msg_count = cur.fetchone()[0]

        db_size = Path(self.db.db_path).stat().st_size / 1024 / 1024

        info_text = (
            f"用户总数: {users_count} | "
            f"聊天数: {chats_count} | "
            f"消息总数: {msg_count} | "
            f"数据库大小: {db_size:.2f} MB"
        )
        self.db_info_label.setText(info_text)

    def refresh_chats_list(self):
        """Refresh the chats list shown in advanced tab."""
        self.chats_table.setRowCount(0)
        rows = self.db.get_chats_info()
        if not rows:
            self.chats_table.setRowCount(0)
            return
        for r in rows:
            cid = r[0]
            cnt = r[1] or 0
            last_ts = r[2]
            last_str = (
                datetime.utcfromtimestamp(last_ts).strftime("%Y-%m-%d %H:%M:%S")
                if last_ts
                else "-"
            )
            row = self.chats_table.rowCount()
            self.chats_table.insertRow(row)
            title = r[3] or ""
            self.chats_table.setItem(row, 0, QTableWidgetItem(str(cid)))
            self.chats_table.setItem(row, 1, QTableWidgetItem(title))
            self.chats_table.setItem(row, 2, QTableWidgetItem(str(cnt)))
            self.chats_table.setItem(row, 3, QTableWidgetItem(f"{last_str} UTC"))

    def clear_database_ui(self):
        """Ask user and clear the entire database."""
        reply = QMessageBox.question(
            self,
            "清空数据库",
            "确定要清空数据库并删除所有数据吗？此操作不可撤销。",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                self.db.clear_database()
            except Exception as e:
                QMessageBox.critical(self, "错误", f"清空数据库失败: {e}")
                return
            # recreate local DB handle and refresh UI
            self.db = DB()
            self.refresh_db_info()
            self.refresh_users_table()
            self.refresh_chats_list()
            QMessageBox.information(self, "成功", "数据库已清空并重建。")

    def refresh_current_tab(self):
        """刷新当前标签页"""
        current_idx = self.tabs.currentIndex()
        if current_idx == 0:  # 用户管理
            self.refresh_users_table()
        elif current_idx == 3:  # 高级
            self.refresh_db_info()

    def closeEvent(self, event):
        """关闭窗口"""
        self.db.close()
        event.accept()


def run_gui():
    """运行GUI应用"""
    app = QApplication(sys.argv)

    # 设置样式
    app.setStyle("Fusion")

    gui = BotGUI()
    gui.show()

    sys.exit(app.exec())
