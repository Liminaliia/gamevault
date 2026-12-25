import requests
import json
import os
import time
from flask import Flask, render_template

app = Flask(__name__)

RAWG_API_KEY = "13c1369b471b4df99d258b5f6c3fa565"
RAWG_URL = "https://api.rawg.io/api/games"
CACHE_FILE = "games_cache.json"
CACHE_TTL = 3600  # кэш живёт 1 час (в секундах)

GAME_LIST = [
    "The Sims 4",
    "Heavy Rain",
    "Detroit: Become Human",
    "Phasmophobia",
    "Resident Evil 4",
    "Lies of P",
    "Tiny Bunny",
    "Ghost Exile"
]

# Переменная для хранения данных в памяти
games_data = []

# ---------- РАБОТА С КЭШЕМ ----------

def load_from_cache():
    """Читаем данные из файла, если они свежие"""
    if not os.path.exists(CACHE_FILE):
        return None
    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        cache = json.load(f)
    # Проверяем, не устарел ли кэш
    if time.time() - cache.get("timestamp", 0) > CACHE_TTL:
        return None
    return cache.get("games", [])

def save_to_cache(games):
    """Сохраняем полученные данные в файл"""
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {"timestamp": time.time(), "games": games},
            f, ensure_ascii=False, indent=2
        )

# ---------- ЗАПРОС К API ----------

def fetch_from_api():
    """Делаем запросы к RAWG (медленно, но один раз)"""
    games = []
    for name in GAME_LIST:
        params = {"key": RAWG_API_KEY, "search": name, "page_size": 1}
        try:
            response = requests.get(RAWG_URL, params=params, timeout=10)
            data = response.json()
            if data.get("results"):
                game = data["results"][0]
                games.append({
                    "name": game["name"],
                    "cover": game.get("background_image", ""),
                    "rating": game.get("rating", "N/A"),
                    "year": (game.get("released") or "Unknown")[:4],
                    "genres": ", ".join([g["name"] for g in game.get("genres", [])][:2]),
                })
        except Exception as e:
            print(f"Ошибка при загрузке {name}: {e}")
    return games

# ---------- ОБЩАЯ ФУНКЦИЯ ----------

def get_games():
    """Возвращает данные: сначала из памяти, потом из кэша, в крайнем случае из API"""
    global games_data
    if games_data:  # уже загружено в память
        return games_data
    cached = load_from_cache()
    if cached is not None:
        games_data = cached
        print("✅ Данные взяты из кэша (быстро)")
    else:
        print("⏳ Кэш пуст, загружаю из API...")
        games_data = fetch_from_api()
        save_to_cache(games_data)
        print("✅ Данные сохранены в кэш")
    return games_data

# ---------- ПРЕДЗАГРУЗКА ПРИ СТАРТЕ СЕРВЕРА ----------
# Запросы уйдут ещё до того, как ты откроешь браузер
get_games()

# ---------- МАРШРУТЫ ----------

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/catalog')
def catalog():
    return render_template('catalog.html', games=get_games())

@app.route('/about')
def about():
    return "Обо мне — страница будет готова на следующем этапе"

@app.route('/contacts')
def contacts():
    return "Контакты — страница будет готова на следующем этапе"

if __name__ == '__main__':
    app.run(debug=True)