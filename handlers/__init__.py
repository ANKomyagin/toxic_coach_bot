from aiogram import Router, F
from aiogram.types import CallbackQuery
from scheduler.tasks import pending_tasks
from database.db_manager import log_task

router = Router()


@router.callback_query(F.data.startswith("done_"))
async def handle_done(callback: CallbackQuery):
    task_name = callback.data.split("_", 1)[1]
    user_id = callback.from_user.id
    task_key = f"{user_id}_{task_name}"

    if task_key in pending_tasks:
        # Отмечаем как выполненное
        await log_task(user_id, task_name, "done")
        del pending_tasks[task_key]  # Удаляем из ожидания (останавливает спам-цикл)

        await callback.message.edit_text(f"✅ ВЫПОЛНЕНО: {task_name}\nМолодец. Можешь ведь, когда захочешь.")
        await callback.answer("Успех записан в статистику!")
    else:
        # Если время вышло, или кнопка уже нажималась
        await callback.answer("Уже поздно! Это действие просрочено или уже отмечено.", show_alert=True)
        await callback.message.edit_reply_markup(reply_markup=None)