import matplotlib.pyplot as plt
import io

# Выключаем GUI-бэкенд, чтобы matplotlib работал на сервере без экрана (в Docker)
plt.switch_backend('Agg')


def generate_plot(stats_data: list, user_name: str) -> io.BytesIO:
    if not stats_data:
        return None

    days = [row[0] for row in stats_data]
    counts = [row[1] for row in stats_data]

    plt.figure(figsize=(8, 5))
    plt.plot(days, counts, marker='o', linestyle='-', color='b', linewidth=2)
    plt.title(f"График продуктивности: {user_name}")
    plt.xlabel("Дата")
    plt.ylabel("Выполнено (раз)")
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.xticks(rotation=45)
    plt.tight_layout()

    # Сохраняем график в буфер памяти
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close()

    return buf