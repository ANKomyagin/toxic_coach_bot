from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from utils.texts import get_toxic_reminder, get_toxic_bump
from database.db_manager import log_task, get_user_sleep
from datetime import datetime, timedelta, timezone

# Создаем надежную Московскую таймзону (UTC+3)
MSK = timezone(timedelta(hours=3))

pending_tasks = {}


def is_sleeping(start_str: str, end_str: str) -> bool:
    if not start_str or not end_str:
        return False
    now = datetime.now(MSK).time()
    start = datetime.strptime(start_str, "%H:%M").time()
    end = datetime.strptime(end_str, "%H:%M").time()

    if start <= end:
        return start <= now <= end
    else:  # Если переход через полночь (с 23:00 до 08:00)
        return now >= start or now <= end


def schedule_new_task(scheduler, bot, task_id, user_id, task_name, task_type, interval, times):
    """Универсальная функция регистрации задачи в планировщике"""
    if task_type == 'interval':
        scheduler.add_job(
            send_reminder,
            trigger='interval',
            minutes=interval,
            kwargs={"bot": bot, "user_id": user_id, "task_id": task_id, "task_name": task_name, "task_type": task_type,
                    "scheduler": scheduler},
            id=f"job_{task_id}_interval",
            replace_existing=True
        )
    elif task_type == 'exact' and times:
        for i, t in enumerate(times.split(',')):
            h, m = map(int, t.strip().split(':'))
            scheduler.add_job(
                send_reminder,
                trigger='cron',
                hour=h, minute=m,
                kwargs={"bot": bot, "user_id": user_id, "task_id": task_id, "task_name": task_name,
                        "task_type": task_type, "scheduler": scheduler},
                id=f"job_{task_id}_exact_{i}",
                replace_existing=True
            )


async def send_reminder(bot: Bot, user_id: int, task_id: int, task_name: str, task_type: str, scheduler):
    # Если задача интервальная, проверяем не спит ли юзер
    if task_type == 'interval':
        sleep_data = await get_user_sleep(user_id)
        if sleep_data:
            if is_sleeping(sleep_data[0], sleep_data[1]):
                return  # Тихо пропускаем интервал

    text = get_toxic_reminder(task_name)
    # Зашиваем ID задачи в кнопку (защита от лимита символов в Telegram)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Выполнено, отвали", callback_data=f"done_{task_id}")]
    ])

    msg = await bot.send_message(chat_id=user_id, text=text, reply_markup=keyboard)

    # Сохраняем ожидание
    task_key = f"{user_id}_{task_id}"
    pending_tasks[task_key] = {"message_id": msg.message_id, "task_name": task_name}

    # Назначаем проверку-доеб (через 5 минут) с учетом правильной таймзоны
    run_time = datetime.now(MSK) + timedelta(minutes=5)
    scheduler.add_job(
        check_status, trigger='date', run_date=run_time,
        kwargs={"bot": bot, "user_id": user_id, "task_id": task_id, "attempt": 1, "scheduler": scheduler}
    )


async def check_status(bot: Bot, user_id: int, task_id: int, attempt: int, scheduler):
    task_key = f"{user_id}_{task_id}"
    if task_key not in pending_tasks:
        return

    task_name = pending_tasks[task_key]["task_name"]
    text = get_toxic_bump(attempt)

    if attempt < 3:
        await bot.send_message(chat_id=user_id, text=text)
        run_time = datetime.now(MSK) + timedelta(minutes=5)
        scheduler.add_job(
            check_status, trigger='date', run_date=run_time,
            kwargs={"bot": bot, "user_id": user_id, "task_id": task_id, "attempt": attempt + 1, "scheduler": scheduler}
        )
    else:
        await bot.send_message(chat_id=user_id, text=text)
        await log_task(user_id, task_name, "missed")
        msg_id = pending_tasks[task_key]["message_id"]
        try:
            await bot.edit_message_text(chat_id=user_id, message_id=msg_id, text=f"❌ ПРОЕБАНО: {task_name}",
                                        reply_markup=None)
        except Exception:
            pass
        del pending_tasks[task_key]