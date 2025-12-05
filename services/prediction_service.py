"""
Микросервис prediction_service
------------------------------

Задача: предоставлять REST API для:
- предсказания цены объекта недвижимости по входным параметрам,
- возврата простой статистики по данным (для графиков на фронте).

Использует:
- models/price_model.pkl        — обученная модель,
- models/model_columns.json     — список признаков,
- data/clean/stats_summary.json — простая статистика.
"""

from pathlib import Path
import json

from flask import Flask, jsonify, request
import pandas as pd
import joblib

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "price_model.pkl"
COLUMNS_JSON = MODELS_DIR / "model_columns.json"
STATS_JSON = BASE_DIR / "data" / "clean" / "stats_summary.json"


def load_model_and_columns():
    """Загружаем модель и список признаков. Если файлов нет — возвращаем None."""
    if not MODEL_PATH.exists() or not COLUMNS_JSON.exists():
        return None, None

    model = joblib.load(MODEL_PATH)
    with open(COLUMNS_JSON, "r", encoding="utf-8") as f:
        cols = json.load(f)["feature_columns"]
    return model, cols


MODEL, FEATURE_COLUMNS = load_model_and_columns()


def build_feature_vector(payload: dict) -> pd.DataFrame:
    """
    Строим DataFrame с признаками из входного JSON.

    Ожидаемые поля входа (теперь только аренда):
    - city (str)
    - district (str)
    - rooms (int)
    - area (float)
    - floor (int)
    """
    base_dict = {
        "city": [payload.get("city", "Moscow")],
        "district": [payload.get("district", "Center")],
        "rooms": [int(payload.get("rooms", 2))],
        "area": [float(payload.get("area", 40.0))],
        "floor": [int(payload.get("floor", 5))],
    }

    df = pd.DataFrame(base_dict)

    # Те же преобразования, что и при обучении
    feature_cols_num = ["rooms", "area", "floor"]
    feature_cols_cat = ["city", "district"]

    df_cat = pd.get_dummies(df[feature_cols_cat], prefix=feature_cols_cat)
    X = pd.concat([df[feature_cols_num], df_cat], axis=1)

    # Очень важно: привести набор колонок к тем же, что были при обучении.
    # Для отсутствующих колонок — подставляем 0.
    for col in FEATURE_COLUMNS:
        if col not in X.columns:
            X[col] = 0
    # А лишние колонки (если появились новые районы и т.п.) — выбрасываем.
    X = X[FEATURE_COLUMNS]

    return X


@app.route("/predict", methods=["POST"])
def predict():
    """
    Основной эндпоинт предсказания.

    Пример входного JSON (аренда):
    {
      "city": "Moscow",
      "district": "Center",
      "rooms": 2,
      "area": 45,
      "floor": 5,
      "offered_price": 80000
    }
    """
    global MODEL, FEATURE_COLUMNS

    if MODEL is None or FEATURE_COLUMNS is None:
        # Пытаемся подгрузить модель ещё раз (вдруг её только что обучили)
        MODEL, FEATURE_COLUMNS = load_model_and_columns()

    if MODEL is None or FEATURE_COLUMNS is None:
        return jsonify({"status": "error", "message": "Model is not trained yet"}), 500

    data = request.get_json(force=True)
    X = build_feature_vector(data)

    predicted_price = float(MODEL.predict(X)[0])

    # Если пользователь передал цену, сравним её с моделью
    offered_price = data.get("offered_price")
    response = {
        "status": "ok",
        "predicted_price": round(predicted_price, 2),
    }

    if offered_price is not None:
        offered_price = float(offered_price)
        diff = offered_price - predicted_price
        rel = (diff / predicted_price) * 100 if predicted_price != 0 else 0.0

        if rel > 10:
            comment = "Цена заметно выше типичной по рынку"
        elif rel < -10:
            comment = "Цена заметно ниже типичной по рынку"
        else:
            comment = "Цена близка к типичной по рынку"

        response.update(
            {
                "offered_price": round(offered_price, 2),
                "difference": round(diff, 2),
                "relative_diff_percent": round(rel, 2),
                "comment": comment,
            }
        )

    return jsonify(response)


@app.route("/stats", methods=["GET"])
def get_stats():
    """
    Возвращает сохранённую статистику из stats_summary.json.
    Этим эндпоинтом пользуется фронт для построения графиков.
    """
    if not STATS_JSON.exists():
        return jsonify({"status": "error", "message": "Stats not found"}), 500

    with open(STATS_JSON, "r", encoding="utf-8") as f:
        stats = json.load(f)

    return jsonify({"status": "ok", "stats": stats})


@app.route("/", methods=["GET"])
def healthcheck():
    return jsonify({"status": "ok", "service": "prediction_service"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5004, debug=True)


