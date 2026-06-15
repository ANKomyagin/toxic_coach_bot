import aiosqlite

DB_NAME = "data/coach_bot.db"


async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        # 1. Таблица пользователей
        await db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, timezone TEXT DEFAULT 'UTC')")

        # Миграция: добавляем настройки сна, если их нет
        for col in [("sleep_start", "'23:00'"), ("sleep_end", "'08:00'")]:
            try:
                await db.execute(f"ALTER TABLE users ADD COLUMN {col[0]} TEXT DEFAULT {col[1]}")
            except aiosqlite.OperationalError:
                pass  # Колонка уже существует

        # 2. Таблица задач
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task_name TEXT,
                interval_minutes INTEGER
            )
        """)

        # Миграция: добавляем типы задач (interval или exact) и точное время
        for col in [("task_type", "'interval'"), ("schedule_times", "NULL")]:
            try:
                await db.execute(f"ALTER TABLE user_tasks ADD COLUMN {col[0]} TEXT DEFAULT {col[1]}")
            except aiosqlite.OperationalError:
                pass

        # 3. Логи
        await db.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task_name TEXT,
                status TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def add_or_update_user(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        await db.commit()


async def set_user_sleep(user_id: int, start: str, end: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET sleep_start = ?, sleep_end = ? WHERE user_id = ?", (start, end, user_id))
        await db.commit()


async def get_user_sleep(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT sleep_start, sleep_end FROM users WHERE user_id = ?", (user_id,)) as cursor:
            return await cursor.fetchone()


async def add_user_task(user_id: int, task_name: str, task_type: str, interval: int | None, times: str | None) -> int:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO user_tasks (user_id, task_name, task_type, interval_minutes, schedule_times) VALUES (?, ?, ?, ?, ?)",
            (user_id, task_name, task_type, interval, times)
        )
        await db.commit()
        return cursor.lastrowid  # Возвращаем ID созданной задачи для планировщика


async def get_all_tasks():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute(
                "SELECT id, user_id, task_name, interval_minutes, task_type, schedule_times FROM user_tasks") as cursor:
            return await cursor.fetchall()


async def get_user_tasks(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute(
                "SELECT id, task_name, task_type, interval_minutes, schedule_times FROM user_tasks WHERE user_id = ?",
                (user_id,)) as cursor:
            return await cursor.fetchall()


async def delete_task(task_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM user_tasks WHERE id = ?", (task_id,))
        await db.commit()


async def log_task(user_id: int, task_name: str, status: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO logs (user_id, task_name, status) VALUES (?, ?, ?)", (user_id, task_name, status))
        await db.commit()


async def get_user_stats(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("""
            SELECT date(timestamp) as day, count(*) FROM logs 
            WHERE user_id = ? AND status = 'done' GROUP BY day ORDER BY day
        """, (user_id,)) as cursor:
            return await cursor.fetchall()