import requests
import json
import os
import time
from flask import Flask, render_template, request, flash, redirect, url_for
from flask_mail import Mail, Message
from dotenv import load_dotenv

# Загружаем пароли из файла .env
load_dotenv()

app = Flask(__name__)

# Секретный ключ для flash-сообщений
app.secret_key = "gamevault_secret_key_2026"

# Настройки почты
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')

mail = Mail(app)

# RAWG API
RAWG_API_KEY = os.getenv('RAWG_API_KEY')
RAWG_URL = "https://api.rawg.io/api/games"
CACHE_FILE = "games_cache.json"
CACHE_TTL = 3600

GAME_LIST = [
    "The Sims 4", "Heavy Rain", "Detroit: Become Human", "Phasmophobia",
    "Resident Evil 4", "Lies of P", "Tiny Bunny", "Ghost Exile"
]

games_data = []

def load_from_cache():
    if not os.path.exists(CACHE_FILE): return None
    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        cache = json.load(f)
    if time.time() - cache.get("timestamp", 0) > CACHE_TTL: return None
    return cache.get("games", [])

def save_to_cache(games):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump({"timestamp": time.time(), "games": games}, f, ensure_ascii=False, indent=2)

def fetch_from_api():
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

def get_games():
    global games_data
    if games_data: return games_data
    cached = load_from_cache()
    if cached is not None:
        games_data = cached
    else:
        games_data = fetch_from_api()
        save_to_cache(games_data)
    return games_data

get_games()

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/catalog')
def catalog():
    return render_template('catalog.html', games=get_games())

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contacts', methods=['GET', 'POST'])
def contacts():
    if request.method == 'POST':
        game_name = request.form.get('game_name')
        user_name = request.form.get('user_name')
        user_email = request.form.get('user_email')
        
        try:
            # Создаём письмо
            msg = Message(
                subject=f"🎮 Новая заявка: {game_name}",
                sender=app.config['MAIL_USERNAME'],
                recipients=[app.config['MAIL_USERNAME']]  # отправляем себе
            )
            msg.body = f"""
Новая заявка на добавление игры в каталог GameVault!

Игра: {game_name}
Имя пользователя: {user_name}
Email пользователя: {user_email}

---
Отправлено через форму на сайте GameVault
            """
            mail.send(msg)
            flash("✅ Спасибо! Твоя заявка отправлена. Я рассмотрю её и добавлю игру в каталог.", "success")
        except Exception as e:
            print(f"Ошибка отправки письма: {e}")
            flash("❌ Произошла ошибка при отправке. Попробуй позже.", "error")
        
        return redirect(url_for('contacts'))
    
    return render_template('contacts.html')

if __name__ == '__main__':
    app.run(debug=True)