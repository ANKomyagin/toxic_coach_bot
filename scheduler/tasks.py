from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from utils.texts import get_toxic_reminder, get_toxic_bump
from database.db_manager import log_task

# Словарь для хранения состояний ожидающих задач (в памяти для простоты)
# Формат: { "user_id_task_name": {"status": "pending", "message_id": 123} }
pending_tasks = {}


async def send_reminder(bot: Bot, user_id: int, task_name: str, scheduler):
    """Первичное отправление напоминания"""
    text = get_toxic_reminder(task_name)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Выполнено, отвали", callback_data=f"done_{task_name}")]
    ])

    msg = await bot.send_message(chat_id=user_id, text=text, reply_markup=keyboard)

    # Записываем, что юзер должен выполнить таску
    task_key = f"{user_id}_{task_name}"
    pending_tasks[task_key] = {"status": "pending", "message_id": msg.message_id}

    # Планируем первую проверку (доеб) через 5 минут
    scheduler.add_job(
        check_status,
        trigger='date',
        # В реале run_date=datetime.now() + timedelta(minutes=5), здесь для теста 10 сек
        kwargs={"bot": bot, "user_id": user_id, "task_name": task_name, "attempt": 1, "scheduler": scheduler}
    )


async def check_status(bot: Bot, user_id: int, task_name: str, attempt: int, scheduler):
    """Механика доебывания: проверяем, нажал ли кнопку"""
    task_key = f"{user_id}_{task_name}"

    # Если задачи нет в pending, значит он уже нажал кнопку
    if task_key not in pending_tasks:
        return

    text = get_toxic_bump(attempt)

    if attempt < 3:
        # Спамим дальше
        await bot.send_message(chat_id=user_id, text=text)
        # Планируем следующий доеб
        scheduler.add_job(
            check_status,
            trigger='date',
            kwargs={"bot": bot, "user_id": user_id, "task_name": task_name, "attempt": attempt + 1,
                    "scheduler": scheduler}
        )
    else:
        # Сдаемся. Пишем в БД пропуск.
        await bot.send_message(chat_id=user_id, text=text)
        await log_task(user_id, task_name, "missed")

        # Редактируем старое сообщение, убираем кнопку, чтобы нельзя было "смухлевать"
        msg_id = pending_tasks[task_key]["message_id"]
        try:
            await bot.edit_message_text(
                chat_id=user_id,
                message_id=msg_id,
                text=f"❌ ПРОЕБАНО: {task_name}",
                reply_markup=None
            )
        except Exception:
            pass  # Если сообщение удалено

        del pending_tasks[task_key]