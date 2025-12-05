"""
Микросервис training_service
----------------------------

Задача: обучить простую модель для оценки цены недвижимости
на основе очищенных данных.

Источник данных:
- по HTTP из etl_service (/clean-data), который читает из SQLite (clean_listings.sqlite3).

Результаты:
- models/price_model.pkl        — сохранённая модель (LinearRegression),
- models/model_columns.json     — список признаков (колонок), на которых обучалась модель,
- data/clean/stats_summary.json — простая статистика по данным.
"""

from pathlib import Path
import json

from flask import Flask, jsonify
import pandas as pd
import requests
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score
import joblib

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parents[1]
STATS_JSON = BASE_DIR / "data" / "clean" / "stats_summary.json"
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "price_model.pkl"
COLUMNS_JSON = MODELS_DIR / "model_columns.json"

# URL etl_service — при запуске на другой машине/в Colab меняется здесь
ETL_SERVICE_URL = "http://127.0.0.1:5002"


def load_clean_data() -> pd.DataFrame:
    """
    Пытаемся получить данные по HTTP у etl_service (/clean-data).
    Сам etl_service читает данные из SQLite (clean_listings.sqlite3).
    """
    try:
        resp = requests.get(f"{ETL_SERVICE_URL}/clean-data", timeout=5)
        if resp.status_code == 200:
            payload = resp.json()
            if payload.get("status") == "ok":
                return pd.DataFrame(payload["data"])
    except Exception:
        # Для учебных целей просто пробрасываем ошибку дальше —
        # если etl_service не отвечает, модель обучить нельзя.
        raise


def prepare_features(df: pd.DataFrame):
    """
    Готовим признаки для модели:
    - числовые колонки: rooms, area, floor
    - категориальные: city, district (deal_type нам больше не нужен,
      так как мы работаем только с арендой).
    """
    feature_cols_num = ["rooms", "area", "floor"]
    feature_cols_cat = ["city", "district"]

    # Целевая переменная
    y = df["price"].values

    # One-hot для категориальных признаков
    df_cat = pd.get_dummies(df[feature_cols_cat], prefix=feature_cols_cat)

    # Объединяем числовые и категориальные
    X = pd.concat([df[feature_cols_num], df_cat], axis=1)

    return X, y, X.columns.tolist()


def compute_stats(df: pd.DataFrame) -> dict:
    """
    Считаем очень простую статистику для визуализаций:
    - средняя цена по районам,
    - средняя цена по числу комнат.
    """
    by_district = (
        df.groupby("district")["price"].mean().round(2).sort_values().to_dict()
    )
    by_rooms = df.groupby("rooms")["price"].mean().round(2).sort_index().to_dict()

    return {
        "mean_price_by_district": by_district,
        "mean_price_by_rooms": by_rooms,
        "rows": int(len(df)),
    }


@app.route("/train", methods=["GET"])
def train_model():
    """
    Эндпоинт обучения модели:
    1. Загружает чистые данные.
    2. Фильтрует только аренду (deal_type == 'rent').
    3. Готовит признаки.
    4. Делит на train/test.
    5. Обучает LinearRegression.
    6. Сохраняет модель и список признаков.
    7. Считает простую статистику и сохраняет в stats_summary.json.
    """
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    STATS_JSON.parent.mkdir(parents=True, exist_ok=True)

    df = load_clean_data()

    # На всякий случай оставляем только строки с арендой
    if "deal_type" in df.columns:
        df = df[df["deal_type"].str.lower() == "rent"]

    if len(df) < 5:
        return jsonify({"status": "error", "message": "Not enough data to train"}), 500

    X, y, cols = prepare_features(df)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42
    )

    model = LinearRegression()
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    r2 = float(r2_score(y_test, y_pred))

    # Сохраняем модель и список колонок
    joblib.dump(model, MODEL_PATH)
    with open(COLUMNS_JSON, "w", encoding="utf-8") as f:
        json.dump({"feature_columns": cols}, f, ensure_ascii=False, indent=2)

    # Сохраняем простую статистику
    stats = compute_stats(df)
    stats["r2_test"] = r2
    with open(STATS_JSON, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    return jsonify(
        {
            "status": "ok",
            "message": "Model trained",
            "rows": int(len(df)),
            "r2_test": r2,
            "model_path": str(MODEL_PATH),
            "columns_path": str(COLUMNS_JSON),
            "stats_path": str(STATS_JSON),
        }
    )


@app.route("/status", methods=["GET"])
def status():
    """Проверка, обучена ли модель."""
    return jsonify(
        {
            "status": "ok",
            "model_exists": MODEL_PATH.exists(),
            "columns_exists": COLUMNS_JSON.exists(),
        }
    )


@app.route("/", methods=["GET"])
def healthcheck():
    return jsonify({"status": "ok", "service": "training_service"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003, debug=True)


