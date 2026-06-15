from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from database.db_manager import add_user_task, get_user_stats
from scheduler.tasks import send_reminder
from utils.stats_gen import generate_plot

router = Router()


class AddHabit(StatesGroup):
    waiting_for_name = State()
    waiting_for_interval = State()


@router.message(CommandStart())
async def start_cmd(message: Message):
    await message.answer(
        "Привет. Я твой персональный токсичный тренер. 🦾\n"
        "Я буду заставлять тебя пить воду, жрать таблетки и не быть куском лени.\n\n"
        "Команды:\n"
        "/add - Добавить новую напоминалку\n"
        "/stats - Твоя статистика"
    )


@router.message(Command("add"))
async def add_cmd(message: Message, state: FSMContext):
    await message.answer("Какую привычку будем вырабатывать? (например: 'Вода 300мл', 'Таблетки')")
    await state.set_state(AddHabit.waiting_for_name)


@router.message(AddHabit.waiting_for_name)
async def habit_name_step(message: Message, state: FSMContext):
    await state.update_data(task_name=message.text)
    await message.answer("Окей. Раз в сколько МИНУТ тебе об этом напоминать? (Напиши просто число, например: 120)")
    await state.set_state(AddHabit.waiting_for_interval)


@router.message(AddHabit.waiting_for_interval)
async def habit_interval_step(message: Message, state: FSMContext, scheduler: AsyncIOScheduler, bot):
    if not message.text.isdigit():
        await message.answer("Число напиши, умник. Раз в сколько минут?")
        return

    interval = int(message.text)
    data = await state.get_data()
    task_name = data['task_name']
    user_id = message.from_user.id

    # Сохраняем в БД
    await add_user_task(user_id, task_name, interval)

    # Добавляем в планировщик регулярную задачу
    scheduler.add_job(
        send_reminder,
        trigger='interval',
        minutes=interval,
        kwargs={"bot": bot, "user_id": user_id, "task_name": task_name, "scheduler": scheduler},
        id=f"job_{user_id}_{task_name}",
        replace_existing=True
    )

    await message.answer(f"Принято. Теперь я буду клевать тебе мозг задачей '{task_name}' каждые {interval} минут.")
    await state.clear()


@router.message(Command("stats"))
async def stats_cmd(message: Message):
    stats = await get_user_stats(message.from_user.id)
    if not stats:
        await message.answer("Какая статистика? Ты еще ни черта не сделал(а).")
        return

    plot_buf = generate_plot(stats, message.from_user.first_name)
    photo = BufferedInputFile(plot_buf.read(), filename="stats.png")

    await message.answer_photo(photo=photo,
                               caption="Вот твой график продуктивности. Смотри и плачь (от счастья или стыда).")