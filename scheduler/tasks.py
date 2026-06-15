from datetime import datetime, timedelta
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from utils.texts import get_toxic_reminder, get_toxic_bump
from database.db_manager import log_task

pending_tasks = {}


async def send_reminder(bot: Bot, user_id: int, task_name: str, scheduler):
    text = get_toxic_reminder(task_name)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Выполнено, отвали", callback_data=f"done_{task_name}")]
    ])

    msg = await bot.send_message(chat_id=user_id, text=text, reply_markup=keyboard)

    task_key = f"{user_id}_{task_name}"
    pending_tasks[task_key] = {"status": "pending", "message_id": msg.message_id}

    # Напоминаем через 5 минут, если не нажата кнопка
    run_time = datetime.now() + timedelta(minutes=5)
    scheduler.add_job(
        check_status,
        trigger='date',
        run_date=run_time,
        kwargs={"bot": bot, "user_id": user_id, "task_name": task_name, "attempt": 1, "scheduler": scheduler}
    )


async def check_status(bot: Bot, user_id: int, task_name: str, attempt: int, scheduler):
    task_key = f"{user_id}_{task_name}"
    if task_key not in pending_tasks:
        return

    text = get_toxic_bump(attempt)

    if attempt < 3:
        await bot.send_message(chat_id=user_id, text=text)
        # Следующий спам через 5 минут
        run_time = datetime.now() + timedelta(minutes=5)
        scheduler.add_job(
            check_status,
            trigger='date',
            run_date=run_time,
            kwargs={"bot": bot, "user_id": user_id, "task_name": task_name, "attempt": attempt + 1,
                    "scheduler": scheduler}
        )
    else:
        await bot.send_message(chat_id=user_id, text=text)
        await log_task(user_id, task_name, "missed")

        msg_id = pending_tasks[task_key]["message_id"]
        try:
            await bot.edit_message_text(
                chat_id=user_id,
                message_id=msg_id,
                text=f"❌ ПРОЕБАНО: {task_name}",
                reply_markup=None
            )
        except Exception:
            pass

        del pending_tasks[task_key]