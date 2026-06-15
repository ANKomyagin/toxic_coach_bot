from aiogram import Router, F
from aiogram.types import CallbackQuery
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from scheduler.tasks import pending_tasks
from database.db_manager import log_task, delete_task

router = Router()


@router.callback_query(F.data.startswith("done_"))
async def handle_done(callback: CallbackQuery):
    task_id = callback.data.split("_")[1]
    user_id = callback.from_user.id
    task_key = f"{user_id}_{task_id}"

    if task_key in pending_tasks:
        task_name = pending_tasks[task_key]["task_name"]
        await log_task(user_id, task_name, "done")
        del pending_tasks[task_key]

        await callback.message.edit_text(f"✅ ВЫПОЛНЕНО: {task_name}\nМолодец. Возьми с полки пирожок.")
        await callback.answer("Успех записан!")
    else:
        await callback.answer("Уже поздно! Или ты уже нажимал.", show_alert=True)
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass


@router.callback_query(F.data.startswith("del_task_"))
async def handle_del_task(callback: CallbackQuery, scheduler: AsyncIOScheduler):
    # Достаем ID задачи
    task_id = int(callback.data.split("_", 2)[2])

    # 1. Удаляем из БД
    await delete_task(task_id)

    # 2. Убиваем все расписания, привязанные к этому ID (особенно полезно, если времен было много)
    for job in scheduler.get_jobs():
        if job.id.startswith(f"job_{task_id}_"):
            scheduler.remove_job(job.id)

    await callback.message.edit_text("❌ Задача удалена. Минус одна ответственность.")
    await callback.answer("Удалено!")