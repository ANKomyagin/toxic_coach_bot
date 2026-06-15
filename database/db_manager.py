import aiosqlite
from datetime import datetime

DB_NAME = "data/coach_bot.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                timezone TEXT DEFAULT 'UTC'
            )
        """)
        # Новая таблица для самих задач (чтобы восстанавливать при перезапуске)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task_name TEXT,
                interval_minutes INTEGER
            )
        """)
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

async def add_user_task(user_id: int, task_name: str, interval_minutes: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO user_tasks (user_id, task_name, interval_minutes) VALUES (?, ?, ?)",
                         (user_id, task_name, interval_minutes))
        await db.commit()

async def get_all_tasks():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT user_id, task_name, interval_minutes FROM user_tasks") as cursor:
            return await cursor.fetchall()

async def log_task(user_id: int, task_name: str, status: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO logs (user_id, task_name, status) VALUES (?, ?, ?)",
                         (user_id, task_name, status))
        await db.commit()

async def get_user_stats(user_id: int):
    # Получаем количество выполненных задач по дням
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("""
            SELECT date(timestamp) as day, count(*) 
            FROM logs 
            WHERE user_id = ? AND status = 'done' 
            GROUP BY day ORDER BY day
        """, (user_id,)) as cursor:
            return await cursor.fetchall()