from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, BufferedInputFile, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, \
    InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime

from database.db_manager import add_or_update_user, add_user_task, get_user_stats, get_user_tasks, set_user_sleep
from scheduler.tasks import schedule_new_task
from utils.stats_gen import generate_plot

router = Router()


class AddHabit(StatesGroup):
    waiting_for_name = State()
    waiting_for_type = State()
    waiting_for_time = State()


class SleepSettings(StatesGroup):
    waiting_for_sleep_time = State()


def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить привычку"), KeyboardButton(text="📋 Мои задачи")],
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="😴 Режим сна")]
        ],
        resize_keyboard=True
    )


@router.message(CommandStart())
async def start_cmd(message: Message):
    await add_or_update_user(message.from_user.id)
    await message.answer(
        "Привет. Я твой персональный токсичный тренер. 🦾\nВыбирай действие в меню ниже.",
        reply_markup=get_main_keyboard()
    )


# --- РЕЖИМ СНА ---
@router.message(F.text == "😴 Режим сна")
async def sleep_cmd(message: Message, state: FSMContext):
    await message.answer("Во сколько ложишься и встаешь? Напиши в формате '23:00-08:00'",
                         reply_markup=ReplyKeyboardRemove())
    await state.set_state(SleepSettings.waiting_for_sleep_time)


@router.message(SleepSettings.waiting_for_sleep_time)
async def process_sleep(message: Message, state: FSMContext):
    try:
        start, end = message.text.split('-')
        datetime.strptime(start.strip(), "%H:%M")
        datetime.strptime(end.strip(), "%H:%M")
        await set_user_sleep(message.from_user.id, start.strip(), end.strip())
        await message.answer(f"Принято. Включаю режим тишины с {start.strip()} до {end.strip()}.",
                             reply_markup=get_main_keyboard())
        await state.clear()
    except Exception:
        await message.answer("Кривой формат! Напиши 'ЧЧ:ММ-ЧЧ:ММ'. Например: 23:00-07:30")


# --- УПРАВЛЕНИЕ ЗАДАЧАМИ ---
@router.message(F.text == "📋 Мои задачи")
async def list_tasks(message: Message):
    tasks = await get_user_tasks(message.from_user.id)
    if not tasks:
        await message.answer("Ты еще ничего не добавил(а). Твоя жизнь пуста.")
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[])
    for t_id, t_name, t_type, t_interval, t_times in tasks:
        desc = f"каждые {t_interval} мин" if t_type == 'interval' else f"в {t_times}"
        btn_text = f"❌ Удалить: {t_name} ({desc})"
        kb.inline_keyboard.append([InlineKeyboardButton(text=btn_text, callback_data=f"del_task_{t_id}")])

    await message.answer("Твои задачи. Нажми крестик, чтобы сдаться и удалить:", reply_markup=kb)


# --- ДОБАВЛЕНИЕ ПРИВЫЧКИ ---
@router.message(F.text == "➕ Добавить привычку")
async def add_cmd(message: Message, state: FSMContext):
    await message.answer("Что за привычку будем вбивать в твой мозг? (Например: 'Вода 300мл')",
                         reply_markup=ReplyKeyboardRemove())
    await state.set_state(AddHabit.waiting_for_name)


@router.message(AddHabit.waiting_for_name)
async def habit_name_step(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    kb = ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="⏱ С интервалом (каждые X мин)")],
        [KeyboardButton(text="⏰ Точное время (каждый день)")]
    ], resize_keyboard=True)
    await message.answer("Как будем напоминать?", reply_markup=kb)
    await state.set_state(AddHabit.waiting_for_type)


@router.message(AddHabit.waiting_for_type)
async def habit_type_step(message: Message, state: FSMContext):
    if "интервал" in message.text.lower():
        await state.update_data(type="interval")
        await message.answer("Раз в сколько МИНУТ напоминать? (например: 120)", reply_markup=ReplyKeyboardRemove())
        await state.set_state(AddHabit.waiting_for_time)
    elif "точное" in message.text.lower():
        await state.update_data(type="exact")
        await message.answer("Напиши время (мск) через запятую. Например: 09:00, 14:30, 20:00",
                             reply_markup=ReplyKeyboardRemove())
        await state.set_state(AddHabit.waiting_for_time)
    else:
        await message.answer("Нажми на кнопку внизу!")


@router.message(AddHabit.waiting_for_time)
async def habit_time_step(message: Message, state: FSMContext, scheduler: AsyncIOScheduler, bot):
    data = await state.get_data()
    t_type = data['type']
    name = data['name']
    user_id = message.from_user.id

    if t_type == "interval":
        if not message.text.isdigit():
            await message.answer("Число пиши!")
            return
        interval = int(message.text)
        task_id = await add_user_task(user_id, name, t_type, interval, None)
        schedule_new_task(scheduler, bot, task_id, user_id, name, t_type, interval, None)
        await message.answer(f"Супер! Задача '{name}' каждые {interval} мин.", reply_markup=get_main_keyboard())

    elif t_type == "exact":
        times = message.text
        try:  # Проверка валидности
            for t in times.split(','):
                datetime.strptime(t.strip(), "%H:%M")
        except ValueError:
            await message.answer("Кривой формат времени. Нужно: '09:00, 15:30'")
            return

        task_id = await add_user_task(user_id, name, t_type, None, times)
        schedule_new_task(scheduler, bot, task_id, user_id, name, t_type, None, times)
        await message.answer(f"Супер! Задача '{name}' в {times} ежедневно.", reply_markup=get_main_keyboard())

    await state.clear()


# --- СТАТИСТИКА ---
@router.message(F.text == "📊 Статистика")
async def stats_cmd(message: Message):
    stats = await get_user_stats(message.from_user.id)
    if not stats:
        await message.answer("Какая статистика? Ты ничего не сделал(а).")
        return
    plot_buf = generate_plot(stats, message.from_user.first_name)
    await message.answer_photo(photo=BufferedInputFile(plot_buf.read(), filename="stats.png"), caption="Твой график.")