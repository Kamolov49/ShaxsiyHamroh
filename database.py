from datetime import date, timedelta
from typing import List, Dict, Any, Optional
import aiosqlite


class Database:
    def __init__(self, db_path: str = "assistant.db") -> None:
        self.db_path = db_path

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL DEFAULT '',
                    full_name TEXT NOT NULL DEFAULT '',
                    last_briefing_date TEXT NOT NULL DEFAULT '',
                    last_active_at TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    feature TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    admin_reply TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL DEFAULT 0,
                    title TEXT NOT NULL,
                    priority TEXT NOT NULL DEFAULT 'medium',
                    is_done INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL DEFAULT 0,
                    text TEXT NOT NULL,
                    remind_at TEXT NOT NULL,
                    is_sent INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL DEFAULT 0,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tag TEXT NOT NULL DEFAULT 'umumiy',
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL DEFAULT 0,
                    tx_type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    note TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS habits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL DEFAULT 0,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS habit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    habit_id INTEGER NOT NULL,
                    log_date TEXT NOT NULL,
                    UNIQUE(habit_id, log_date),
                    FOREIGN KEY(habit_id) REFERENCES habits(id) ON DELETE CASCADE
                )
                """
            )

            async with db.execute("PRAGMA table_info(users)") as cur:
                ucols = {row[1] for row in await cur.fetchall()}
            if "last_active_at" not in ucols:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN last_active_at TEXT NOT NULL DEFAULT ''"
                )
            if "briefing_enabled" not in ucols:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN briefing_enabled INTEGER NOT NULL DEFAULT 1"
                )
            if "briefing_hour" not in ucols:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN briefing_hour INTEGER NOT NULL DEFAULT 8"
                )
            if "monthly_budget" not in ucols:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN monthly_budget REAL NOT NULL DEFAULT 0"
                )
            if "is_banned" not in ucols:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN is_banned INTEGER NOT NULL DEFAULT 0"
                )

            async with db.execute("PRAGMA table_info(reminders)") as cur:
                rcols = {row[1] for row in await cur.fetchall()}
            if "repeat_type" not in rcols:
                await db.execute(
                    "ALTER TABLE reminders ADD COLUMN repeat_type TEXT NOT NULL DEFAULT 'none'"
                )

            # Eski bitta-foydalanuvchili baza bo'lsa, user_id ustunini qo'shish
            for table in ("tasks", "reminders", "notes", "transactions", "habits"):
                async with db.execute(f"PRAGMA table_info({table})") as cur:
                    cols = {row[1] for row in await cur.fetchall()}
                if "user_id" not in cols:
                    await db.execute(
                        f"ALTER TABLE {table} ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0"
                    )

            await db.commit()

    # --- FOYDALANUVCHILAR (USERS) ---
    async def upsert_user(
        self, user_id: int, username: str, full_name: str, now_iso: str
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO users (user_id, username, full_name, last_active_at, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    full_name = excluded.full_name,
                    last_active_at = excluded.last_active_at
                """,
                (user_id, username, full_name, now_iso, now_iso),
            )
            await db.commit()

    async def get_users_for_briefing(
        self, today_str: str, hour: int
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT * FROM users
                WHERE last_briefing_date != ?
                  AND briefing_enabled = 1
                  AND briefing_hour = ?
                  AND is_banned = 0
                """,
                (today_str, hour),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def mark_user_briefing_sent(self, user_id: int, today_str: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE users SET last_briefing_date = ? WHERE user_id = ?",
                (today_str, user_id),
            )
            await db.commit()

    # --- VAZIFALAR (TASKS) ---
    async def add_task(
        self, user_id: int, title: str, priority: str, created_at: str
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "INSERT INTO tasks (user_id, title, priority, created_at) VALUES (?, ?, ?, ?)",
                (user_id, title, priority, created_at),
            )
            await db.commit()
            return cur.lastrowid

    async def get_tasks(
        self, user_id: int, include_done: bool = False
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            query = (
                "SELECT * FROM tasks WHERE user_id = ? ORDER BY is_done ASC, "
                "CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, id DESC"
                if include_done
                else "SELECT * FROM tasks WHERE user_id = ? AND is_done = 0 ORDER BY "
                "CASE priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, id DESC"
            )
            async with db.execute(query, (user_id,)) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def toggle_task(self, user_id: int, task_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE tasks SET is_done = CASE WHEN is_done = 0 THEN 1 ELSE 0 END "
                "WHERE id = ? AND user_id = ?",
                (task_id, user_id),
            )
            await db.commit()

    async def delete_task(self, user_id: int, task_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)
            )
            await db.commit()

    # --- ESLATMALAR (REMINDERS) ---
    async def add_reminder(
        self,
        user_id: int,
        text: str,
        remind_at: str,
        created_at: str,
        repeat_type: str = "none",
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "INSERT INTO reminders (user_id, text, remind_at, repeat_type, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, text, remind_at, repeat_type, created_at),
            )
            await db.commit()
            return cur.lastrowid

    async def get_pending_reminders(self, user_id: int) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM reminders WHERE user_id = ? AND is_sent = 0 ORDER BY remind_at ASC",
                (user_id,),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def get_due_reminders(self, now_iso: str) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM reminders WHERE is_sent = 0 AND remind_at <= ?",
                (now_iso,),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def mark_reminder_sent(self, reminder_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE reminders SET is_sent = 1 WHERE id = ?", (reminder_id,)
            )
            await db.commit()

    async def delete_reminder(self, user_id: int, reminder_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM reminders WHERE id = ? AND user_id = ?",
                (reminder_id, user_id),
            )
            await db.commit()

    # --- QAYDLAR (NOTES) ---
    async def add_note(
        self, user_id: int, title: str, content: str, tag: str, created_at: str
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "INSERT INTO notes (user_id, title, content, tag, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, title, content, tag.lower(), created_at),
            )
            await db.commit()
            return cur.lastrowid

    async def get_notes(self, user_id: int, query: str = "") -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if query:
                like = f"%{query.lower()}%"
                async with db.execute(
                    """
                    SELECT * FROM notes
                    WHERE user_id = ? AND (LOWER(title) LIKE ? OR LOWER(content) LIKE ? OR LOWER(tag) LIKE ?)
                    ORDER BY id DESC LIMIT 20
                    """,
                    (user_id, like, like, like),
                ) as cur:
                    return [dict(r) for r in await cur.fetchall()]
            async with db.execute(
                "SELECT * FROM notes WHERE user_id = ? ORDER BY id DESC LIMIT 20",
                (user_id,),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def get_note(self, user_id: int, note_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id)
            ) as cur:
                row = await cur.fetchone()
                return dict(row) if row else None

    async def delete_note(self, user_id: int, note_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id)
            )
            await db.commit()

    # --- MOLIYA (FINANCE) ---
    async def add_transaction(
        self,
        user_id: int,
        tx_type: str,
        amount: float,
        category: str,
        note: str,
        created_at: str,
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                """
                INSERT INTO transactions (user_id, tx_type, amount, category, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, tx_type, amount, category, note, created_at),
            )
            await db.commit()
            return cur.lastrowid

    async def get_finance_summary(
        self, user_id: int, start_iso: str, end_iso: str
    ) -> Dict[str, Any]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT tx_type, SUM(amount) as total
                FROM transactions
                WHERE user_id = ? AND created_at >= ? AND created_at <= ?
                GROUP BY tx_type
                """,
                (user_id, start_iso, end_iso),
            ) as cur:
                totals = {r["tx_type"]: r["total"] for r in await cur.fetchall()}

            async with db.execute(
                """
                SELECT category, SUM(amount) as total
                FROM transactions
                WHERE user_id = ? AND tx_type = 'expense' AND created_at >= ? AND created_at <= ?
                GROUP BY category
                ORDER BY total DESC
                """,
                (user_id, start_iso, end_iso),
            ) as cur:
                categories = [dict(r) for r in await cur.fetchall()]

            return {
                "income": totals.get("income", 0.0),
                "expense": totals.get("expense", 0.0),
                "categories": categories,
            }

    # --- ODATLAR (HABITS) ---
    async def add_habit(self, user_id: int, name: str, created_at: str) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "INSERT INTO habits (user_id, name, created_at) VALUES (?, ?, ?)",
                (user_id, name, created_at),
            )
            await db.commit()
            return cur.lastrowid

    async def get_habits_with_status(
        self, user_id: int, today_str: str
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM habits WHERE user_id = ? ORDER BY id ASC", (user_id,)
            ) as cur:
                habits = [dict(r) for r in await cur.fetchall()]

            for h in habits:
                async with db.execute(
                    "SELECT log_date FROM habit_logs WHERE habit_id = ? ORDER BY log_date DESC",
                    (h["id"],),
                ) as lcur:
                    dates = [r["log_date"] for r in await lcur.fetchall()]
                h["done_today"] = today_str in dates
                h["streak"] = self._calc_streak(dates, today_str)
            return habits

    def _calc_streak(self, dates_desc: List[str], today_str: str) -> int:
        if not dates_desc:
            return 0
        date_set = set(dates_desc)
        cur_d = date.fromisoformat(today_str)
        if today_str not in date_set:
            cur_d = cur_d - timedelta(days=1)
        streak = 0
        while cur_d.isoformat() in date_set:
            streak += 1
            cur_d = cur_d - timedelta(days=1)
        return streak

    async def toggle_habit_today(
        self, user_id: int, habit_id: int, today_str: str
    ) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id FROM habits WHERE id = ? AND user_id = ?",
                (habit_id, user_id),
            ) as hcur:
                if not await hcur.fetchone():
                    return False

            async with db.execute(
                "SELECT id FROM habit_logs WHERE habit_id = ? AND log_date = ?",
                (habit_id, today_str),
            ) as cur:
                exists = await cur.fetchone()
            if exists:
                await db.execute("DELETE FROM habit_logs WHERE id = ?", (exists[0],))
                await db.commit()
                return False
            await db.execute(
                "INSERT INTO habit_logs (habit_id, log_date) VALUES (?, ?)",
                (habit_id, today_str),
            )
            await db.commit()
            return True

    async def delete_habit(self, user_id: int, habit_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM habit_logs WHERE habit_id IN "
                "(SELECT id FROM habits WHERE id = ? AND user_id = ?)",
                (habit_id, user_id),
            )
            await db.execute(
                "DELETE FROM habits WHERE id = ? AND user_id = ?",
                (habit_id, user_id),
            )
            await db.commit()

    # --- AI SUHBAT TARIXI (AI HISTORY) ---
    async def add_ai_message(
        self, user_id: int, role: str, content: str, created_at: str
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO ai_history (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, role, content, created_at),
            )
            await db.commit()

    async def get_ai_history(
        self, user_id: int, limit: int = 10
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT role, content FROM ai_history
                WHERE user_id = ?
                ORDER BY id DESC LIMIT ?
                """,
                (user_id, limit),
            ) as cur:
                rows = [dict(r) for r in await cur.fetchall()]
        rows.reverse()
        return rows

    async def clear_ai_history(self, user_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM ai_history WHERE user_id = ?", (user_id,))
            await db.commit()

    # --- FAOLLIK VA ADMIN STATISTIKA ---
    async def log_activity(
        self, user_id: int, feature: str, created_at: str
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO activity_logs (user_id, feature, created_at) VALUES (?, ?, ?)",
                (user_id, feature, created_at),
            )
            await db.commit()

    async def get_admin_stats(
        self, today_str: str, week_ago_iso: str
    ) -> Dict[str, Any]:
        async with aiosqlite.connect(self.db_path) as db:
            async def scalar(q: str, params: tuple = ()) -> int:
                async with db.execute(q, params) as cur:
                    row = await cur.fetchone()
                    return int(row[0]) if row and row[0] is not None else 0

            today_prefix = f"{today_str}%"
            return {
                "total_users": await scalar("SELECT COUNT(*) FROM users"),
                "active_today": await scalar(
                    "SELECT COUNT(*) FROM users WHERE last_active_at LIKE ?",
                    (today_prefix,),
                ),
                "active_7d": await scalar(
                    "SELECT COUNT(*) FROM users WHERE last_active_at >= ?",
                    (week_ago_iso,),
                ),
                "new_today": await scalar(
                    "SELECT COUNT(*) FROM users WHERE created_at LIKE ?",
                    (today_prefix,),
                ),
                "total_tasks": await scalar("SELECT COUNT(*) FROM tasks"),
                "done_tasks": await scalar("SELECT COUNT(*) FROM tasks WHERE is_done = 1"),
                "pending_reminders": await scalar(
                    "SELECT COUNT(*) FROM reminders WHERE is_sent = 0"
                ),
                "total_notes": await scalar("SELECT COUNT(*) FROM notes"),
                "total_transactions": await scalar("SELECT COUNT(*) FROM transactions"),
                "total_habits": await scalar("SELECT COUNT(*) FROM habits"),
                "ai_requests": await scalar(
                    "SELECT COUNT(*) FROM ai_history WHERE role = 'user'"
                ),
            }

    async def get_users_page(
        self, offset: int = 0, limit: int = 10
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT u.*,
                       (SELECT COUNT(*) FROM activity_logs a WHERE a.user_id = u.user_id) AS actions_count
                FROM users u
                ORDER BY u.last_active_at DESC, u.created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def get_all_user_ids(self) -> List[int]:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT user_id FROM users") as cur:
                return [int(r[0]) for r in await cur.fetchall()]

    async def get_top_features(self, week_ago_iso: str = "") -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if week_ago_iso:
                async with db.execute(
                    """
                    SELECT feature, COUNT(*) AS cnt
                    FROM activity_logs
                    WHERE created_at >= ?
                    GROUP BY feature
                    ORDER BY cnt DESC
                    """,
                    (week_ago_iso,),
                ) as cur:
                    return [dict(r) for r in await cur.fetchall()]
            async with db.execute(
                """
                SELECT feature, COUNT(*) AS cnt
                FROM activity_logs
                GROUP BY feature
                ORDER BY cnt DESC
                """
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def update_reminder_time(self, reminder_id: int, new_remind_at: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE reminders SET remind_at = ? WHERE id = ?",
                (new_remind_at, reminder_id),
            )
            await db.commit()

    # --- FOYDALANUVCHI SOZLAMALARI & TIZIM ---
    async def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT u.*,
                       (SELECT COUNT(*) FROM activity_logs a WHERE a.user_id = u.user_id) AS actions_count
                FROM users u WHERE u.user_id = ?
                """,
                (user_id,),
            ) as cur:
                row = await cur.fetchone()
                return dict(row) if row else None

    async def update_user_settings(
        self,
        user_id: int,
        briefing_enabled: Optional[int] = None,
        briefing_hour: Optional[int] = None,
        monthly_budget: Optional[float] = None,
    ) -> None:
        fields, params = [], []
        if briefing_enabled is not None:
            fields.append("briefing_enabled = ?")
            params.append(briefing_enabled)
        if briefing_hour is not None:
            fields.append("briefing_hour = ?")
            params.append(briefing_hour)
        if monthly_budget is not None:
            fields.append("monthly_budget = ?")
            params.append(monthly_budget)
        if not fields:
            return
        params.append(user_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                f"UPDATE users SET {', '.join(fields)} WHERE user_id = ?", params
            )
            await db.commit()

    async def set_user_ban(self, user_id: int, banned: bool) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE users SET is_banned = ? WHERE user_id = ?",
                (1 if banned else 0, user_id),
            )
            await db.commit()

    async def search_users(self, query: str) -> List[Dict[str, Any]]:
        q = query.strip().lstrip("@")
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if q.isdigit():
                async with db.execute(
                    """
                    SELECT u.*,
                           (SELECT COUNT(*) FROM activity_logs a WHERE a.user_id = u.user_id) AS actions_count
                    FROM users u WHERE u.user_id = ?
                    """,
                    (int(q),),
                ) as cur:
                    return [dict(r) for r in await cur.fetchall()]
            like = f"%{q.lower()}%"
            async with db.execute(
                """
                SELECT u.*,
                       (SELECT COUNT(*) FROM activity_logs a WHERE a.user_id = u.user_id) AS actions_count
                FROM users u
                WHERE LOWER(u.username) LIKE ? OR LOWER(u.full_name) LIKE ?
                ORDER BY u.last_active_at DESC LIMIT 10
                """,
                (like, like),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def get_app_setting(self, key: str, default: str = "0") -> str:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ) as cur:
                row = await cur.fetchone()
                return row[0] if row else default

    async def set_app_setting(self, key: str, value: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            await db.commit()

    async def get_daily_dynamics(self, days_list: List[str]) -> List[Dict[str, Any]]:
        results = []
        async with aiosqlite.connect(self.db_path) as db:
            for d in days_list:
                like = f"{d}%"
                async with db.execute(
                    "SELECT COUNT(*) FROM users WHERE created_at LIKE ?", (like,)
                ) as c1:
                    new_u = int((await c1.fetchone())[0])
                async with db.execute(
                    "SELECT COUNT(*) FROM activity_logs WHERE created_at LIKE ?", (like,)
                ) as c2:
                    acts = int((await c2.fetchone())[0])
                async with db.execute(
                    "SELECT COUNT(*) FROM ai_history WHERE role = 'user' AND created_at LIKE ?",
                    (like,),
                ) as c3:
                    ai_q = int((await c3.fetchone())[0])
                results.append(
                    {"date": d, "new_users": new_u, "actions": acts, "ai_queries": ai_q}
                )
        return results

    async def cleanup_old_logs(self, cutoff_iso: str) -> Dict[str, int]:
        async with aiosqlite.connect(self.db_path) as db:
            c1 = await db.execute(
                "DELETE FROM activity_logs WHERE created_at < ?", (cutoff_iso,)
            )
            c2 = await db.execute(
                "DELETE FROM ai_history WHERE created_at < ?", (cutoff_iso,)
            )
            await db.commit()
            await db.execute("VACUUM")
            return {
                "activity_deleted": c1.rowcount or 0,
                "ai_deleted": c2.rowcount or 0,
            }

    # --- MUROJAATLAR (TICKETS) ---
    async def create_ticket(
        self, user_id: int, category: str, message: str, created_at: str
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "INSERT INTO tickets (user_id, category, message, created_at) VALUES (?, ?, ?, ?)",
                (user_id, category, message, created_at),
            )
            await db.commit()
            return cur.lastrowid

    async def count_open_tickets(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT COUNT(*) FROM tickets WHERE status = 'open'"
            ) as cur:
                row = await cur.fetchone()
                return int(row[0]) if row else 0

    async def get_tickets(
        self, status: str = "open", limit: int = 20
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT t.*, u.username, u.full_name
                FROM tickets t
                LEFT JOIN users u ON u.user_id = t.user_id
                WHERE t.status = ?
                ORDER BY t.id DESC
                LIMIT ?
                """,
                (status, limit),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def get_ticket(self, ticket_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT t.*, u.username, u.full_name
                FROM tickets t
                LEFT JOIN users u ON u.user_id = t.user_id
                WHERE t.id = ?
                """,
                (ticket_id,),
            ) as cur:
                row = await cur.fetchone()
                return dict(row) if row else None

    async def reply_ticket(self, ticket_id: int, reply_text: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE tickets SET admin_reply = ?, status = 'closed' WHERE id = ?",
                (reply_text, ticket_id),
            )
            await db.commit()

    async def close_ticket(self, ticket_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE tickets SET status = 'closed' WHERE id = ?", (ticket_id,)
            )
            await db.commit()
