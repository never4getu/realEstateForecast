"""
Простой скрипт-пример запросов к микросервисам.

Запускать после того, как вы подняли сервисы:
- data_ingestion_service (порт 5001)
- etl_service (порт 5002)
- training_service (порт 5003)
- prediction_service (порт 5004)
"""

import time

import requests


def call_ingestion():
    print("1) Вызов /ingest (загрузка данных в грязную зону)...")
    r = requests.get("http://127.0.0.1:5001/ingest", timeout=5)
    print("Статус:", r.status_code)
    print("Ответ:", r.json())


def call_etl():
    print("2) Вызов /run_etl (очистка и запись в чистую зону)...")
    r = requests.get("http://127.0.0.1:5002/run_etl", timeout=5)
    print("Статус:", r.status_code)
    print("Ответ:", r.json())


def call_train():
    print("3) Вызов /train (обучение модели)...")
    r = requests.get("http://127.0.0.1:5003/train", timeout=5)
    print("Статус:", r.status_code)
    print("Ответ:", r.json())


def call_predict():
    print("4) Вызов /predict (предсказание цены)...")
    payload = {
        "city": "Moscow",
        "district": "Center",
        "rooms": 2,
        "area": 45,
        "floor": 5,
        "deal_type": "rent",
        "offered_price": 80000,
    }
    r = requests.post(
        "http://127.0.0.1:5004/predict", json=payload, timeout=5
    )
    print("Статус:", r.status_code)
    print("Ответ:", r.json())


if __name__ == "__main__":
    # Небольшие паузы, чтобы сервисы успели стартовать, если вы только что их запустили.
    time.sleep(1)
    call_ingestion()
    time.sleep(1)
    call_etl()
    time.sleep(1)
    call_train()
    time.sleep(1)
    call_predict()


