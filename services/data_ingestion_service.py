"""
Микросервис data_ingestion_service
----------------------------------

Задача: имитировать загрузку "открытых данных" по недвижимости
и сохранить их в "грязную" зону (аналог MongoDB).

В реальном проекте здесь можно было бы:
- читать CSV/JSON по HTTP(S) из портала открытых данных,
- сохранять документы в MongoDB через pymongo.

В этом учебном примере:
- мы читаем CSV из data/source/open_flats_sample.csv,
- "грязная база" — это CSV data/raw/raw_listings.csv.
"""

from pathlib import Path
import sys

from flask import Flask, jsonify
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

# Добавляем корень проекта в sys.path, чтобы можно было импортировать createdataset,
# даже если мы запускаем этот файл как скрипт: `python services/data_ingestion_service.py`
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Импортируем генератор датасета аренды уже после настройки sys.path
from createdataset import generate_rent_dataset

app = Flask(__name__)

RAW_DIR = BASE_DIR / "data" / "raw"
RAW_CSV = RAW_DIR / "raw_listings.csv"


@app.route("/ingest", methods=["GET"])
def ingest_data():
    """
    Простой эндпоинт, который:
    1. Генерирует учебный датасет по аренде (createdataset.generate_rent_dataset).
    2. Сохраняет его в грязную зону (raw_listings.csv).

    В реальной жизни вместо генерации мы бы забирали данные
    с портала открытых данных и складывали, например, в MongoDB.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    # Генерируем новый датасет ТОЛЬКО по аренде прямо в raw_listings.csv
    generate_rent_dataset(output_file=str(RAW_CSV), num_rows=1000)

    df = pd.read_csv(RAW_CSV)

    # На всякий случай перезаписываем (чтобы гарантировать совместимость формата)
    df.to_csv(RAW_CSV, index=False)

    return jsonify(
        {
            "status": "ok",
            "message": "Data ingested to raw zone",
            "rows": int(len(df)),
            "raw_file": str(RAW_CSV),
        }
    )


@app.route("/", methods=["GET"])
def healthcheck():
    """Простой healthcheck, чтобы убедиться, что сервис жив."""
    return jsonify({"status": "ok", "service": "data_ingestion_service"})


if __name__ == "__main__":
    # Запускаем Flask на 5001 порту.
    # В Google Colab/на другой машине этот файл можно запустить в отдельной VM.
    app.run(host="0.0.0.0", port=5001, debug=True)


