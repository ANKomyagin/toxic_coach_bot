import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN
from database.db_manager import init_db
from handlers import callbacks
from scheduler.tasks import send_reminder

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone="Europe/Moscow")


@dp.message(CommandStart())
async def start_cmd(message: Message):
    await message.answer(
        "Привет. Я твой персональный токсичный тренер. \n"
        "Я буду заставлять тебя пить воду, жрать таблетки и не быть куском лени.\n\n"
        "Сейчас я запущу тестовое напоминание о воде. Жди."
    )
    # Для теста: планируем задачу через 5 секунд после старта
    scheduler.add_job(
        send_reminder,
        trigger='date',
        kwargs={"bot": bot, "user_id": message.from_user.id, "task_name": "Вода 300мл", "scheduler": scheduler}
    )


async def main():
    await init_db()

    # Регистрируем роутеры
    dp.include_router(callbacks.router)

    # Запускаем планировщик
    scheduler.start()

    # Запускаем поллинг
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())