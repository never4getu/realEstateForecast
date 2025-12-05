"""
Простой скрипт для получения реальных объявлений с Циан и
преобразования их в тот же формат датасета, который используется
в учебном проекте:

    city,district,rooms,area,floor,deal_type,price

Важно:
- этот скрипт НЕ интегрирован в микросервисы проекта;
- он просто создаёт отдельный CSV-файл с данными,
  который можно потом изучать отдельно или вручную
  подставить в пайплайн вместо синтетического датасета.

Для работы нужен пакет cianparser:

    pip install cianparser

Документация: https://pypi.org/project/cianparser/
"""

import csv
from pathlib import Path

import cianparser


# --------------------------
# Настройки скрипта
# --------------------------

# Город / локация на Циан (должна быть в list_locations())
CITY_NAME = "Москва"

# Тип сделки: берём долгосрочную аренду
CIAN_DEAL_TYPE = "rent_long"

# Диапазон страниц для парсинга (чтобы не перегружать сайт)
START_PAGE = 1
END_PAGE = 1  # можно увеличить, но тогда сбор займёт больше времени

# Выходной CSV в формате проекта
OUTPUT_FILE = Path("cian_rent_dataset.csv")


def normalize_rooms(rooms_value) -> int:
    """
    Нормализуем количество комнат:
    - числа оставляем как есть,
    - 'studio' считаем как 1 комната,
    - если значение непонятное — возвращаем 1.
    """
    if rooms_value is None:
        return 1
    if isinstance(rooms_value, (int, float)):
        return int(rooms_value)
    s = str(rooms_value).strip().lower()
    if s in ("studio", "студия"):
        return 1
    try:
        return int(s)
    except ValueError:
        return 1


def collect_flats() -> list[dict]:
    """
    Загружаем объявления с Циан с помощью cianparser и
    приводим их к нашему формату полей.
    """
    parser = cianparser.CianParser(location=CITY_NAME)

    # Получаем "сырые" данные от библиотеки.
    raw_data = parser.get_flats(
        deal_type=CIAN_DEAL_TYPE,
        rooms="all",  # все варианты комнат
        with_saving_csv=False,
        additional_settings={"start_page": START_PAGE, "end_page": END_PAGE},
    )

    result_rows: list[dict] = []

    for item in raw_data:
        try:
            city = item.get("location", CITY_NAME)
            district = item.get("district") or "Unknown"
            rooms = normalize_rooms(item.get("rooms_count"))
            area = float(item.get("total_meters"))
            floor = int(item.get("floor"))
            price = float(item.get("price"))

            # В проекте deal_type — просто 'rent' для аренды.
            deal_type = "rent"

            # Фильтруем совсем странные значения (ноль или отрицательная цена/площадь).
            if area <= 0 or price <= 0:
                continue

            result_rows.append(
                {
                    "city": city,
                    "district": district,
                    "rooms": rooms,
                    "area": area,
                    "floor": floor,
                    "deal_type": deal_type,
                    "price": price,
                }
            )
        except Exception:
            # Если каких-то полей не хватает или типы кривые — просто пропускаем запись.
            continue

    return result_rows


def save_to_csv(rows: list[dict], output_file: Path) -> None:
    """
    Сохраняем список словарей в CSV в формате:
    city,district,rooms,area,floor,deal_type,price
    """
    if not rows:
        print("Нет данных для сохранения (список пуст).")
        return

    fieldnames = ["city", "district", "rooms", "area", "floor", "deal_type", "price"]

    with output_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Сохранено {len(rows)} строк в файл {output_file.resolve()}")


if __name__ == "__main__":
    print(f"Парсим объявления Циан для города: {CITY_NAME} ...")
    flats = collect_flats()
    print(f"Получено записей после очистки: {len(flats)}")
    save_to_csv(flats, OUTPUT_FILE)