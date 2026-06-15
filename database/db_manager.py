import aiosqlite

DB_NAME = "coach_bot.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        # Таблица пользователей
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                timezone TEXT DEFAULT 'UTC'
            )
        """)
        # Таблица логов (для графиков)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task_name TEXT,
                status TEXT, -- 'done' или 'missed'
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()

async def log_task(user_id: int, task_name: str, status: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO logs (user_id, task_name, status) VALUES (?, ?, ?)",
                         (user_id, task_name, status))
        await db.commit()