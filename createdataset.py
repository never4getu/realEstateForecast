import csv
import random

# Чтобы результаты были воспроизводимыми
random.seed(42)

# Количество записей в датасете (можно менять при вызове функции)
NUM_ROWS = 1000

# Возможные значения
cities = ["Moscow"]
districts = [
    "Center",
    "North",
    "South",
    "East",
    "West",
    "North-East",
    "North-West",
    "South-East",
    "South-West",
]

# Теперь генерируем ТОЛЬКО аренду.
deal_types = ["rent"]
room_options = [1, 2, 3, 4]

# Диапазоны площадей (кв. м) в зависимости от количества комнат
area_ranges = {
    1: (25, 45),    # студии/маленькие однушки
    2: (35, 70),
    3: (50, 100),
    4: (70, 160),
}

# Базовые ставки аренды за 1 м² (условные, в рублях) по количеству комнат.
# Чем больше комнат, тем дешевле цена за м² (обычная рыночная логика).
base_price_per_m2 = {
    1: 2500,   # студии / однушки
    2: 2200,
    3: 2000,
    4: 1800,
}

# Множители по районам: центр дороже, удалённые районы дешевле.
district_multipliers = {
    "Center": 1.4,
    "North": 1.0,
    "South": 0.95,
    "East": 0.95,
    "West": 1.05,
    "North-East": 1.0,
    "North-West": 1.05,
    "South-East": 0.9,
    "South-West": 1.1,
}

def generate_rent_dataset(output_file: str = "real_estate_dataset.csv", num_rows: int = NUM_ROWS) -> None:
    """
    Генерируем учебный датасет ТОЛЬКО про аренду.
    В столбце deal_type всегда будет 'rent'.
    Цена зависит от:
    - площади (area),
    - количества комнат,
    - района,
    - этажа (слабый эффект),
    плюс небольшой случайный шум.
    """
    with open(output_file, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        # Заголовок
        writer.writerow(["city", "district", "rooms", "area", "floor", "deal_type", "price"])

        for _ in range(num_rows):
            city = random.choice(cities)
            district = random.choice(districts)
            rooms = random.choice(room_options)
            deal_type = "rent"

            # Площадь
            area_min, area_max = area_ranges[rooms]
            area = random.randint(area_min, area_max)

            # Этаж (1–30, условно реалистично для Москвы)
            floor = random.randint(1, 30)

            # ----- Формируем цену аренды -----
            # 1) Базовая ставка за м² в зависимости от комнат
            base_per_m2 = base_price_per_m2[rooms]

            # 2) Поправка на район
            district_coef = district_multipliers.get(district, 1.0)

            # 3) Небольшой эффект этажа:
            #    низкие и очень высокие этажи чуть дешевле, средние — чуть дороже.
            if floor <= 2 or floor >= 25:
                floor_coef = 0.9
            elif 3 <= floor <= 8:
                floor_coef = 1.05
            else:
                floor_coef = 1.0

            # 4) Добавляем случайный шум, чтобы данные были не идеально линейные
            noise_coef = random.uniform(0.85, 1.15)

            # Итоговая цена: площадь * ставка * районный коэффициент * этаж * шум
            price = int(area * base_per_m2 * district_coef * floor_coef * noise_coef)

            writer.writerow([city, district, rooms, area, floor, deal_type, price])


if __name__ == "__main__":
    # При самостоятельном запуске файла генерируем датасет в корне проекта.
    output_file = "real_estate_dataset.csv"
    generate_rent_dataset(output_file=output_file, num_rows=NUM_ROWS)
    print(f"Готово! Файл сохранён как {output_file}")
