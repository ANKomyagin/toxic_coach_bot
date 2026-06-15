import random

def get_toxic_reminder(task_name: str) -> str:
    phrases = [
        f"Эй, ленивая жопа! Время: {task_name}. Или так и будешь сидеть?",
        f"Твой организм просит {task_name}. Хватит игнорить!",
        f"Поднимай свой зад, пора делать: {task_name}. Жду отчет!"
    ]
    return random.choice(phrases)

def get_toxic_bump(attempt: int) -> str:
    if attempt == 1:
        return "Алло! Кнопку 'Выполнено' за тебя Пушкин нажимать будет?"
    elif attempt == 2:
        return "Я смотрю, кто-то решил забить на свои же цели. Ну-ну."
    return "Всё, я сдаюсь. Твое здоровье — твои проблемы. Записал тебе пропуск. Стыдоба."