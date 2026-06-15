import asyncio
import logging
from aiogram import Bot, Dispatcher
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN
from database.db_manager import init_db, get_all_tasks
from handlers import callbacks, commands
from scheduler.tasks import schedule_new_task

logging.basicConfig(level=logging.INFO)


async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    # Указываем планировщику корректную зону
    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")

    await init_db()

    dp.include_router(callbacks.router)
    dp.include_router(commands.router)

    # Прокидываем бот и шедулер
    dp.workflow_data.update({"scheduler": scheduler, "bot": bot})

    # Восстанавливаем расписание после перезапуска
    tasks = await get_all_tasks()
    for task_id, user_id, task_name, interval, task_type, times in tasks:
        schedule_new_task(scheduler, bot, task_id, user_id, task_name, task_type, interval, times)

    logging.info(f"Восстановлено {len(tasks)} задач.")

    scheduler.start()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())