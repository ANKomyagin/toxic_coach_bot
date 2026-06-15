import asyncio
import logging
from aiogram import Bot, Dispatcher
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN
from database.db_manager import init_db, get_all_tasks
from handlers import callbacks, commands
from scheduler.tasks import send_reminder

logging.basicConfig(level=logging.INFO)


async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")

    await init_db()

    # Регистрируем роутеры
    dp.include_router(callbacks.router)
    dp.include_router(commands.router)

    # Прокидываем bot и scheduler во все обработчики (нужно для команды /add)
    dp.workflow_data.update({"scheduler": scheduler, "bot": bot})

    # Восстанавливаем задачи из БД при перезапуске бота
    tasks = await get_all_tasks()
    for user_id, task_name, interval in tasks:
        scheduler.add_job(
            send_reminder,
            trigger='interval',
            minutes=interval,
            kwargs={"bot": bot, "user_id": user_id, "task_name": task_name, "scheduler": scheduler},
            id=f"job_{user_id}_{task_name}",
            replace_existing=True
        )

    logging.info(f"Восстановлено {len(tasks)} задач из базы данных.")

    scheduler.start()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())