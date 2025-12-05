"""
Микросервис etl_service
-----------------------

Задача: прочитать данные из "грязной" зоны, очистить и сохранить
в "чистую" зону.

Грязная зона: CSV data/raw/raw_listings.csv (аналог MongoDB).
Чистая зона: SQLite data/clean/clean_listings.sqlite3 (упрощённый аналог PostgreSQL).

В реальном проекте вместо SQLite могла бы быть настоящая PostgreSQL:
- чтение из MongoDB (pymongo) или другого источника,
- запись в PostgreSQL (psycopg2 / SQLAlchemy).
"""

from pathlib import Path
import sqlite3

from flask import Flask, jsonify
import pandas as pd

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_CSV = BASE_DIR / "data" / "raw" / "raw_listings.csv"
CLEAN_DIR = BASE_DIR / "data" / "clean"
# Файл SQLite, который будет играть роль "чистой" базы (аналог PostgreSQL)
CLEAN_DB = CLEAN_DIR / "clean_listings.sqlite3"


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Простая функция очистки данных.
    Здесь специально всё максимально понятно:
    - убираем строки с пустыми значениями в ключевых полях,
    - фильтруем нереалистичные значения цены и площади,
    - приводим типы.
    """
    # Удаляем строки с пропусками в основных колонках
    required_cols = ["city", "district", "rooms", "area", "floor", "deal_type", "price"]
    df = df.dropna(subset=required_cols)

    # Приводим типы к ожидаемым
    df["rooms"] = df["rooms"].astype(int)
    df["area"] = df["area"].astype(float)
    df["floor"] = df["floor"].astype(int)
    df["price"] = df["price"].astype(float)

    # Фильтруем слишком маленькие/большие значения (простая бизнес-логика)
    df = df[df["area"] >= 10]
    df = df[df["price"] > 0]

    # Нормализуем deal_type (нижний регистр)
    df["deal_type"] = df["deal_type"].str.lower().str.strip()

    return df


def save_to_sqlite(df: pd.DataFrame, db_path: Path) -> None:
    """
    Сохраняем очищенный DataFrame в SQLite.

    Здесь SQLite играет роль простой реляционной БД (аналог PostgreSQL),
    но без необходимости поднимать отдельный сервер.
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Создаём таблицу, если её ещё нет.
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS clean_listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT,
            district TEXT,
            rooms INTEGER,
            area REAL,
            floor INTEGER,
            deal_type TEXT,
            price REAL
        )
        """
    )

    # Очищаем таблицу перед новой загрузкой (batch-обновление данных).
    cur.execute("DELETE FROM clean_listings")

    # Вставляем данные по строкам.
    rows = list(
        df[["city", "district", "rooms", "area", "floor", "deal_type", "price"]].itertuples(
            index=False, name=None
        )
    )
    cur.executemany(
        """
        INSERT INTO clean_listings (city, district, rooms, area, floor, deal_type, price)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )

    conn.commit()
    conn.close()


@app.route("/run_etl", methods=["GET"])
def run_etl():
    """
    Эндпоинт, который:
    1. Читает грязные данные из raw_listings.csv.
    2. Очищает их.
    3. Записывает в clean_listings.sqlite3 (SQLite).

    SQLite здесь выступает как "чистая" реляционная база, упрощённый аналог PostgreSQL,
    но без отдельного сервера.
    """
    if not RAW_CSV.exists():
        return jsonify({"status": "error", "message": f"Raw file not found: {RAW_CSV}"}), 500

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    # При каждом запуске ETL начинаем "с чистого листа":
    # если ранее существовала БД чистой зоны, удаляем файл,
    # чтобы не накапливались артефакты от старых запусков.
    if CLEAN_DB.exists():
        CLEAN_DB.unlink()

    raw_df = pd.read_csv(RAW_CSV)
    rows_before = len(raw_df)

    clean_df = clean_dataframe(raw_df)
    rows_after = len(clean_df)

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    # Хранилище "чистой" зоны — SQLite
    save_to_sqlite(clean_df, CLEAN_DB)

    return jsonify(
        {
            "status": "ok",
            "message": "ETL finished",
            "rows_before": int(rows_before),
            "rows_after": int(rows_after),
            "clean_db": str(CLEAN_DB),
        }
    )


@app.route("/clean-data", methods=["GET"])
def get_clean_data():
    """
    Возвращает часть очищенных данных в JSON.
    Этот эндпоинт будет использовать training_service по HTTP.

    Основной источник — SQLite (таблица clean_listings).
    """
    if CLEAN_DB.exists():
        conn = sqlite3.connect(CLEAN_DB)
        # Забираем первые 100 строк из таблицы
        df = pd.read_sql_query(
            "SELECT city, district, rooms, area, floor, deal_type, price FROM clean_listings LIMIT 100",
            conn,
        )
        conn.close()
    else:
        return jsonify(
            {
                "status": "error",
                "message": f"SQLite DB ({CLEAN_DB}) with clean data not found",
            }
        ), 500

    sample = df

    return jsonify(
        {
            "status": "ok",
            "rows": int(len(sample)),
            "data": sample.to_dict(orient="records"),
        }
    )


@app.route("/", methods=["GET"])
def healthcheck():
    return jsonify({"status": "ok", "service": "etl_service"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=True)


