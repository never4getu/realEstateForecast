"""
Фронт-сервис на Flask
---------------------

Задача:
- отобразить простую HTML-форму для ввода параметров квартиры,
- отправить запрос к prediction_service по HTTP,
- показать предсказанную цену и простой анализ,
- построить и показать 1–2 графика по данным.
"""

from pathlib import Path
from flask import Flask, render_template, request
import requests
import matplotlib

# Очень важно для серверного режима (в т.ч. на macOS):
# используем безоконный backend, чтобы matplotlib не пытался
# открывать GUI-окна (иначе получаем ошибку NSWindow ... main thread).
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parents[1]

# Явно указываем Flask, где лежат шаблоны и статика:
# templates/ и static/ находятся в корне проекта, а не в папке services/.
app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)
STATIC_PLOTS_DIR = BASE_DIR / "static" / "plots"
STATIC_PLOTS_DIR.mkdir(parents=True, exist_ok=True)

# URL prediction_service — при запуске на другой машине/в Colab меняется здесь
PREDICTION_SERVICE_URL = "http://127.0.0.1:5004"


def fetch_stats() -> dict:
    """
    Запрашиваем статистику у prediction_service.
    Если сервис недоступен, возвращаем пустой словарь.
    """
    try:
        resp = requests.get(f"{PREDICTION_SERVICE_URL}/stats", timeout=5)
        if resp.status_code == 200:
            payload = resp.json()
            if payload.get("status") == "ok":
                return payload.get("stats", {})
    except Exception:
        return {}
    return {}


def build_plots(stats: dict):
    """
    Строим простые графики на основе статистики:
    - средняя цена по районам (bar),
    - средняя цена по числу комнат (bar).
    Графики сохраняются в static/plots/, а HTML-шаблон подхватывает их по имени.
    """
    if not stats:
        return

    # Гистограмма средних цен по районам
    by_district = stats.get("mean_price_by_district", {})
    if by_district:
        districts = list(by_district.keys())
        prices = list(by_district.values())
        plt.figure(figsize=(6, 4))
        plt.bar(districts, prices)
        plt.ylabel("Средняя цена")
        plt.xlabel("Район")
        plt.title("Средняя цена по районам")
        plt.xticks(rotation=30)
        plt.tight_layout()
        plt.savefig(STATIC_PLOTS_DIR / "price_by_district.png")
        plt.close()

    # Средняя цена по числу комнат
    by_rooms = stats.get("mean_price_by_rooms", {})
    if by_rooms:
        rooms = list(by_rooms.keys())
        prices = list(by_rooms.values())
        plt.figure(figsize=(6, 4))
        plt.bar([str(r) for r in rooms], prices)
        plt.ylabel("Средняя цена")
        plt.xlabel("Кол-во комнат")
        plt.title("Средняя цена в зависимости от числа комнат")
        plt.tight_layout()
        plt.savefig(STATIC_PLOTS_DIR / "price_vs_area.png")
        plt.close()


@app.route("/", methods=["GET", "POST"])
def index():
    """
    Главная страница:
    - при GET показывает форму с дефолтами;
    - при POST отправляет данные в prediction_service, показывает результат
      и сохраняет введённые значения в полях формы.
    """
    prediction_result = None
    error_message = None

    # Значения формы, которые будем переиспользовать и в шаблоне, и при запросе в API
    form_values = {
        "city": request.form.get("city", "Moscow"),
        "district": request.form.get("district", "Center"),
        "rooms": request.form.get("rooms", "2"),
        "area": request.form.get("area", "45"),
        "floor": request.form.get("floor", "5"),
        "offered_price": request.form.get("offered_price", ""),
    }

    if request.method == "POST":
        # Подготовим данные для запроса к prediction_service
        api_payload = {
            "city": form_values["city"],
            "district": form_values["district"],
            "rooms": int(form_values["rooms"]),
            "area": float(form_values["area"]),
            "floor": int(form_values["floor"]),
        }

        if form_values["offered_price"]:
            try:
                api_payload["offered_price"] = float(form_values["offered_price"])
            except ValueError:
                # Если не число — просто игнорируем, но значение в форме оставляем
                pass

        try:
            resp = requests.post(
                f"{PREDICTION_SERVICE_URL}/predict", json=api_payload, timeout=5
            )
            if resp.status_code == 200:
                prediction_result = resp.json()
            else:
                error_message = f"Ошибка от сервиса предсказаний: {resp.status_code}"
        except Exception as e:
            error_message = f"Не удалось обратиться к сервису предсказаний: {e}"

    # Строим графики на основе сохранённой статистики
    stats = fetch_stats()
    build_plots(stats)

    return render_template(
        "index.html",
        form_values=form_values,
        prediction=prediction_result,
        error=error_message,
        stats=stats,
    )


if __name__ == "__main__":
    # В проде debug=False, для учебного примера оставляем debug=True
    app.run(host="0.0.0.0", port=5010, debug=True)


