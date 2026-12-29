import os, re, json, time, uuid, threading
import html as htmllib
from datetime import date, datetime
import requests
from functools import wraps
from flask import (Flask, render_template, request, session, redirect,
                   url_for, flash, jsonify, abort)
from flask_mail import Mail, Message
from dotenv import load_dotenv
import recommender as rec

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "gamevault_secret_key_2026")
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
mail = Mail(app)

ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'gamevault')
RAWG_API_KEY = os.getenv('RAWG_API_KEY')
RAWG_URL = "https://api.rawg.io/api/games"
STEAM_URL = "https://store.steampowered.com/api/appdetails"
CACHE_FILE = "games_cache.json"
STEAM_CACHE_FILE = "steam_cache.json"
STORE_FILE = "games.json"
EVENTS_FILE = "events.json"
CACHE_TTL = 3600
STEAM_TTL = 7 * 24 * 3600
PRICE_TTL = 6 * 3600
EVENTS_LIMIT = 400
STORE_LOCK = threading.Lock()
EVENTS_LOCK = threading.Lock()

CHAR_DIR = os.path.join(app.static_folder, "images", "characters")
os.makedirs(CHAR_DIR, exist_ok=True)
CHAR_EXTS = ("png", "webp", "jpg", "jpeg")

CHARACTERS = [
    dict(slug="leon", name="Леон С. Кеннеди", match="resident evil 4", kicker="Resident Evil 4", acc="#E4353F",
         quote="Деревня в Испании, пропавшая дочь президента и очень плохой день. За мной — если хочешь жить."),
    dict(slug="connor", name="Коннор", match="detroit", kicker="Detroit: Become Human", acc="#35C7F0",
         quote="Меня зовут Коннор. Я андроид, присланный «Киберлайф». Моя задача — найти отклонившихся."),
    dict(slug="norman", name="Норман Джейден", match="heavy rain", kicker="Heavy Rain", acc="#2FB6C9",
         quote="Дождь не смоет правду. ARI видит то, что скрыто от всех остальных."),
    dict(slug="p", name="Пи", match="lies of p", kicker="Lies of P", acc="#F5B942",
         quote="Марионетки не лгут. Но я научился — и это делает меня человеком."),
    dict(slug="bunny", name="Зайчик", match="tiny bunny", kicker="Tiny Bunny", acc="#FF3B3B",
         quote="Не ходи в лес. Посёлок засыпает, а он уже ждёт у кромки деревьев."),
    dict(slug="sim", name="Симка", match="sims", kicker="The Sims 4", acc="#3DDC84",
         quote="Сул-сул! Построй дом, найди работу, влюбись — и случайно устрой пожар на кухне."),
]

SEED = [
    dict(query="The Sims 4", steam=1222670, slug="the-sims-4"),
    dict(query="Heavy Rain", steam=960910, slug="heavy-rain"),
    dict(query="Detroit: Become Human", steam=1222140, slug="detroit-become-human"),
    dict(query="Phasmophobia", steam=739630, slug="phasmophobia"),
    dict(query="Resident Evil 4 (2005)", steam=254700, slug="resident-evil-4-2005"),
    dict(query="Lies of P", steam=1627720, slug="lies-of-p"),
    dict(query="Tiny Bunny", steam=None, slug="tiny-bunny"),
    dict(query="Ghost Exile", steam=None, slug="ghost-exile"),
]

DEFAULTS = {
    "the-sims-4": dict(my=9, quote="Сул-сул!",
        desc="Симулятор жизни, в котором я строю дома, ломаю судьбы и устраиваю пожары на кухне. Идеальная песочница: никаких целей, кроме тех, что придумаешь сам.",
        pros=["Полная свобода творчества", "Строительство и дизайн интерьеров", "Моды и бесконечные дополнения", "Идеально, чтобы расслабиться"]),
    "ghost-exile": dict(my=8, quote="Он уже в доме.",
        desc="Кооперативный инди-хоррор про охоту на призраков: оборудование, ритуалы изгнания и очень нервные ночи с друзьями.",
        pros=["Густая атмосфера ужаса", "Кооператив с друзьями", "Разные типы призраков и тактик"]),
    "heavy-rain": dict(my=10, quote="Дождь не смоет правду.",
        desc="Интерактивная драма о четырёх судьбах и одном убийце. Каждый выбор меняет историю, а дождь не прекращается ни на минуту.",
        pros=["Сюжет, который держит до финала", "Выборы с настоящими последствиями", "Норман Джейден и расследования в ARI", "Саундтрек и постановка"]),
    "phasmophobia": dict(my=9, quote="Не начинай охоту… пожалуйста.",
        desc="Мы заходим в тёмный дом, шепчем призраку в спиритический ящик и молимся, чтобы он не начал охоту. Лучший кооп-хоррор для голосовых криков.",
        pros=["Кооператив до 4 игроков", "Призрак слышит твой голос", "Оборудование, улики и расследования"]),
    "detroit-become-human": dict(my=10, quote="Я — Коннор, андроид «Киберлайф».",
        desc="История трёх андроидов, которые хотят стать людьми. Коннор, Кара и Маркус — и десятки развилок, за которые потом стыдно или гордо.",
        pros=["Огромная вариативность сюжета", "Коннор и Хэнк — лучший дуэт", "Графика и актёрская игра", "Каждое прохождение уникально"]),
    "tiny-bunny": dict(my=8, quote="Не ходи в лес. Зайчик ждёт.",
        desc="Чёрно-белая визуальная новелла про посёлок у леса, где пропадают дети. Зайчик улыбается — и это страшнее любого скримера.",
        pros=["Атмосфера русского хоррора", "Уникальный рисунок и музыка", "Сюжет с ветками и тайнами"]),
    "resident-evil-4-2005": dict(my=10, quote="За мной, если хочешь жить.",
        desc="Оригинал 2005 года: Леон, глухая испанская деревня и бензопила. Эталонный survival-horror, который переизобрёл камеру через плечо и который я перепрохожу ради идеальных выстрелов в голову.",
        pros=["Идеальный темп и постановка", "Леон Кеннеди и Эшли Грэм", "Баланс экшена и хоррора", "Легендарные боссы и деревня"]),
    "lies-of-p": dict(my=9, quote="Марионетки могут лгать.",
        desc="Мрачная Belle Époque, город Крат и марионетка, которая учится лгать. Лучший soulslike не от FromSoftware, что я проходила.",
        pros=["Боевая система и парирования", "Потрясающий арт-дирекшн", "Злые и честные боссы", "История Пиноккио наоборот"]),
}

FALLBACK_REQ = {
    "the-sims-4": (
        "64-разрядные процессор и операционная система\nОС: Windows 7 (SP1), 8, 8.1 или 10 (64-bit)\n"
        "Процессор: Intel Core 2 Duo 1.8 ГГц / AMD Athlon 64 Dual-Core 4000+ или эквивалент\n"
        "Оперативная память: 4 GB ОЗУ\n"
        "Видеокарта: NVIDIA GeForce 6600 / ATI Radeon X1300 / Intel GMA X4500 — 128 MB видеопамяти, поддержка Pixel Shader 3.0\n"
        "DirectX: версии 9.0\nМесто на диске: 26 GB",
        "64-разрядные процессор и операционная система\nОС: Windows 7, 8, 8.1 или 10 (64-bit)\n"
        "Процессор: Intel Core i5 или быстрее / AMD Athlon X4\nОперативная память: 8 GB ОЗУ\n"
        "Видеокарта: NVIDIA GeForce GTX 650 или лучше — 1 GB видеопамяти\nDirectX: версии 9.0\nМесто на диске: 51 GB"),
    "heavy-rain": (
        "64-разрядные процессор и операционная система\nОС: Windows 7 или новее (64-bit)\n"
        "Процессор: Intel Core i5-4430 @ 3.0 GHz / AMD FX-6300 @ 3.5 GHz\nОперативная память: 4 GB ОЗУ\n"
        "Видеокарта: Nvidia GeForce GTX 660 with 2GB VRAM / AMD Radeon HD 7870 with 2GB VRAM\n"
        "DirectX: версии 11\nМесто на диске: 35 GB",
        "64-разрядные процессор и операционная система\nОС: Windows 7 или новее (64-bit)\n"
        "Процессор: Intel Core i5-6600 @ 3.3 GHz / AMD Ryzen 3 1300X @ 3.4 GHz\nОперативная память: 8 GB ОЗУ\n"
        "Видеокарта: Nvidia GeForce GTX 970 with 4GB VRAM / AMD Radeon R9 290 with 4GB VRAM\n"
        "DirectX: версии 11\nМесто на диске: 35 GB"),
    "detroit-become-human": (
        "64-разрядные процессор и операционная система\nОС: Windows 10 (64 bit)\n"
        "Процессор: Intel Core i5-2300 @ 2.8 GHz or AMD Ryzen 3 1200 @ 3.1GHz or AMD FX-8350 @ 4.2GHz\n"
        "Оперативная память: 8 GB ОЗУ\n"
        "Видеокарта: Nvidia GeForce GTX 780 or AMD HD 7950 with 3GB VRAM minimum (Support of Vulkan 1.1 required)\n"
        "Место на диске: 55 GB",
        "64-разрядные процессор и операционная система\nОС: Windows 10 (64 bit)\n"
        "Процессор: Intel Core i5-6600 @ 3.3 GHz or AMD Ryzen 3 1300 X @ 3.4 GHz\nОперативная память: 12 GB ОЗУ\n"
        "Видеокарта: Nvidia GeForce GTX 1060 or AMD Radeon RX 580 with 4GB VRAM minimum (Support of Vulkan 1.1 required)\n"
        "Место на диске: 55 GB"),
    "phasmophobia": (
        "64-разрядные процессор и операционная система\nОС: Windows 10 64Bit\n"
        "Процессор: Intel Core i5-4590 / AMD Ryzen 5 2600\nОперативная память: 8 GB ОЗУ\n"
        "Видеокарта: NVIDIA GTX 970 / AMD Radeon R9 390\nDirectX: версии 11\nМесто на диске: 21 GB",
        "64-разрядные процессор и операционная система\nОС: Windows 10 64Bit\n"
        "Процессор: Intel Core i5-10600 / AMD Ryzen 5 3600\nОперативная память: 8 GB ОЗУ\n"
        "Видеокарта: NVIDIA RTX 2060 / AMD Radeon RX 5700\nDirectX: версии 11\nМесто на диске: 21 GB"),
    "resident-evil-4-2005": (
        "ОС: Windows XP / Vista / 7 / 8\n"
        "Процессор: Intel Core 2 Duo 2.4 Ghz or better, AMD Athlon X2 2.8 Ghz or better\n"
        "Оперативная память: 2 GB ОЗУ\nВидеокарта: NVIDIA GeForce 8800GTS or better, ATI Radeon HD 4850 or better\n"
        "DirectX: версии 9.0c\nМесто на диске: 15 GB\nЗвуковая карта: стандартное аудиоустройство",
        "ОС: Windows 7 / 8\nПроцессор: Intel Core 2 Quad 2.7 Ghz or better, AMD Phenom II X4 3 Ghz or better\n"
        "Оперативная память: 4 GB ОЗУ\nВидеокарта: NVIDIA GeForce GTX 560 or better, ATI Radeon HD 6950 or better\n"
        "DirectX: версии 9.0c\nМесто на диске: 15 GB\nЗвуковая карта: стандартное аудиоустройство"),
    "lies-of-p": (
        "64-разрядные процессор и операционная система\nОС: Windows 10 64bit\n"
        "Процессор: AMD Ryzen 3 1200 / Intel Core i3-6300\nОперативная память: 8 GB ОЗУ\n"
        "Видеокарта: AMD Radeon RX 560 4GB / NVIDIA GeForce GTX 960 4GB\nDirectX: версии 12\nМесто на диске: 30 GB",
        "64-разрядные процессор и операционная система\nОС: Windows 10 64bit\n"
        "Процессор: AMD Ryzen 5 3600 / Intel Core i5-8600\nОперативная память: 16 GB ОЗУ\n"
        "Видеокарта: AMD Radeon RX Vega 56 8GB / NVIDIA GeForce GTX 1070 8GB\nDirectX: версии 12\nМесто на диске: 30 GB"),
    "tiny-bunny": (
        "ОС: Windows 7\nПроцессор: 2 GHz\nОперативная память: 2 GB ОЗУ\nВидеокарта: 512 MB видеопамяти\nМесто на диске: 3 GB",
        "ОС: Windows 10\nПроцессор: Intel Core i3\nОперативная память: 4 GB ОЗУ\nВидеокарта: 1 GB видеопамяти\nМесто на диске: 3 GB"),
    "ghost-exile": (
        "64-разрядные процессор и операционная система\nОС: Windows 10 64Bit\n"
        "Процессор: Intel Core i5-4590 / AMD Ryzen 5 2600\nОперативная память: 8 GB ОЗУ\n"
        "Видеокарта: NVIDIA GTX 970 / AMD Radeon R9 390\nDirectX: версии 11\nМесто на диске: 12 GB",
        "64-разрядные процессор и операционная система\nОС: Windows 10 64Bit\n"
        "Процессор: Intel Core i5-10600 / AMD Ryzen 5 3600\nОперативная память: 16 GB ОЗУ\n"
        "Видеокарта: NVIDIA RTX 2060 / AMD Radeon RX 5700\nDirectX: версии 12\nМесто на диске: 12 GB"),
}

FIELD_LABELS = {
    "name": "название", "genres": "жанры", "year": "год выпуска",
    "my_rating": "моя оценка", "rating": "рейтинг RAWG", "description": "описание",
    "quote": "цитата", "pros": "плюсы", "req_min": "мин. требования",
    "req_rec": "рек. требования", "cover": "обложка", "steam_appid": "Steam appid",
}

KIND_LABELS = {
    "sale": "Скидка", "price": "Цена", "sale_end": "Скидка закончилась",
    "create": "Добавление", "update": "Изменение", "delete": "Удаление",
    "restore": "Восстановление", "bulk_delete": "Массовое удаление",
    "steam": "Steam", "character": "Персонаж",
}


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-") or "game"


def steam_cover(appid):
    return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900_2x.jpg" if appid else ""


def steam_header(appid):
    return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg" if appid else ""


def steam_page(appid):
    return f"https://store.steampowered.com/app/{appid}/" if appid else ""


# ---------------- RAWG ----------------
def rawg_search(name, precise=False):
    if not RAWG_API_KEY or not name:
        return None
    params = {"key": RAWG_API_KEY, "search": name, "page_size": 1}
    if precise:
        params["search_precise"] = "true"
        params["search_exact"] = "true"
    try:
        r = requests.get(RAWG_URL, params=params, timeout=10)
        res = r.json().get("results")
        if res:
            g = res[0]
            return dict(rawg_id=g["id"], name=g["name"], cover=g.get("background_image") or "",
                        rating=g.get("rating") or 0, year=(g.get("released") or "----")[:4],
                        genres=", ".join(x["name"] for x in g.get("genres", [])[:2]))
    except Exception as e:
        print("RAWG:", e)
    return None


def rawg_steam_appid(rawg_id):
    if not RAWG_API_KEY or not rawg_id:
        return None
    try:
        r = requests.get(f"{RAWG_URL}/{rawg_id}/stores", params={"key": RAWG_API_KEY}, timeout=10)
        for s in r.json().get("results", []):
            m = re.search(r"store\.steampowered\.com/app/(\d+)", s.get("url", ""))
            if m:
                return int(m.group(1))
    except Exception as e:
        print("RAWG stores:", e)
    return None


# ---------------- STEAM: требования ----------------
LABEL_MAP = {
    "os": "ОС", "processor": "Процессор", "memory": "Оперативная память",
    "graphics": "Видеокарта", "directx": "DirectX", "storage": "Место на диске",
    "sound card": "Звуковая карта", "additional notes": "Дополнительно",
    "network": "Сеть", "vr support": "Поддержка VR", "hard drive": "Место на диске",
    "hard disk space": "Место на диске", "video card": "Видеокарта",
}


def normalize_line(line):
    if re.match(r"(?i)^(requires a )?64-bit processor and operating system$", line):
        return "64-разрядные процессор и операционная система"
    m = re.match(r"^([A-Za-z][A-Za-z ]{0,28}):\s*(.*)$", line)
    if m and m.group(1).strip().lower() in LABEL_MAP:
        return f"{LABEL_MAP[m.group(1).strip().lower()]}: {m.group(2).strip()}"
    return line


def parse_requirements(raw):
    if not isinstance(raw, str) or not raw.strip():
        return ""
    s = re.sub(r"(?i)<br\s*/?>", "\n", raw)
    s = re.sub(r"(?i)</(li|p|div|tr)>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmllib.unescape(s)
    out = []
    for line in s.splitlines():
        line = line.strip().lstrip("•").strip()
        if not line:
            continue
        line = re.sub(r"(?i)^(minimum|recommended|минимальные|рекомендуемые)\s*:\s*", "", line).strip()
        if not line or re.match(r"(?i)^(minimum|recommended|минимальные|рекомендуемые)$", line):
            continue
        line = normalize_line(line)
        if line and line not in out:
            out.append(line)
    return "\n".join(out)


def spec_summary(text):
    ram = disk = vram = ""
    for line in (text or "").splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip().lower(); v = v.strip()
        if ("память" in k or k in ("memory", "ram")) and not ram:
            ram = re.sub(r"\s*(ОЗУ|RAM)\s*$", "", v, flags=re.I).strip()
        if ("диске" in k or "storage" in k or "hard" in k) and not disk:
            disk = re.sub(r"\s*(available space|доступного места)\s*$", "", v, flags=re.I).strip()
        if ("видеокарта" in k or "graphics" in k or "video" in k) and not vram:
            m = (re.search(r"(\d+(?:[.,]\d+)?)\s*(GB|ГБ|MB|МБ)\s*(?:of\s+)?(?:Video\s*RAM|VRAM|видеопамяти)", v, re.I)
                 or re.search(r"with\s+(\d+(?:[.,]\d+)?)\s*(GB|ГБ|MB|МБ)", v, re.I)
                 or re.search(r"(\d+)\s*(GB|ГБ)\b", v))
            if m:
                vram = f"{m.group(1)} {m.group(2).upper()}"
    return dict(ram=ram, disk=disk, vram=vram)


def steam_load_cache():
    try:
        with open(STEAM_CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def steam_save_cache(c):
    try:
        with open(STEAM_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False)
    except OSError:
        pass


def steam_fetch(appid):
    if not appid:
        return None
    appid = str(appid)
    cache = steam_load_cache()
    hit = cache.get(appid)
    if hit and time.time() - hit.get("ts", 0) < STEAM_TTL:
        return hit["data"]
    for lang in ("russian", "english"):
        try:
            r = requests.get(STEAM_URL, params={"appids": appid, "l": lang}, timeout=12)
            block = r.json().get(appid, {})
            if not block.get("success"):
                continue
            d = block.get("data", {})
            pc = d.get("pc_requirements") or {}
            if isinstance(pc, list):
                pc = {}
            data = dict(minimum=parse_requirements(pc.get("minimum", "")),
                        recommended=parse_requirements(pc.get("recommended", "")),
                        name=d.get("name", ""), header=d.get("header_image") or steam_header(appid),
                        url=steam_page(appid), lang=lang)
            if data["minimum"] or data["recommended"]:
                cache[appid] = {"ts": time.time(), "data": data}
                steam_save_cache(cache)
                return data
        except Exception as e:
            print("Steam:", e)
    return None


# ---------------- STEAM: цены и скидки ----------------
CURRENCY_SIGN = {"RUB": "₽", "USD": "$", "EUR": "€", "GBP": "£", "KZT": "₸",
                 "UAH": "₴", "BYN": "Br", "TRY": "₺", "PLN": "zł"}


def money(units, currency):
    if units is None:
        return ""
    val = units / 100.0
    sign = CURRENCY_SIGN.get(currency, currency or "")
    return f"{int(round(val))} {sign}" if abs(val - round(val)) < 0.005 else f"{val:.2f} {sign}"


def steam_price(appid):
    if not appid:
        return None
    try:
        r = requests.get(STEAM_URL, params={"appids": str(appid), "filters": "price_overview",
                                            "cc": "ru", "l": "russian"}, timeout=12)
        block = r.json().get(str(appid), {})
        if not block.get("success"):
            return None
        data = block.get("data") or {}
        if isinstance(data, list):
            return None
        po = data.get("price_overview")
        if not po:
            return dict(free=True, initial=0, final=0, discount=0, currency="RUB",
                        initial_text="Бесплатно", final_text="Бесплатно")
        cur = po.get("currency", "RUB")
        return dict(free=False, initial=po.get("initial", 0), final=po.get("final", 0),
                    discount=int(po.get("discount_percent", 0)), currency=cur,
                    initial_text=po.get("initial_formatted") or money(po.get("initial"), cur),
                    final_text=po.get("final_formatted") or money(po.get("final"), cur))
    except Exception as e:
        print("steam price:", e)
        return None


PRICE_STATE = {"running": False, "last": 0.0, "checked": 0, "total": 0}


def check_prices_async():
    if PRICE_STATE["running"]:
        return False
    PRICE_STATE["running"] = True
    PRICE_STATE["checked"] = 0
    threading.Thread(target=_price_worker, daemon=True).start()
    return True


def _price_worker():
    try:
        games = list(GAMES)
        PRICE_STATE["total"] = len(games)
        for g in games:
            appid = g.get("steam_appid")
            if not appid:
                appid = rawg_steam_appid(g.get("rawg_id"))
                if appid:
                    g["steam_appid"] = int(appid)
            PRICE_STATE["checked"] += 1
            if not appid:
                continue
            p = steam_price(appid)
            if not p:
                continue
            old = g.get("price") or {}
            p["checked"] = time.time()
            g["price"] = p
            if not p.get("free"):
                od, nd = int(old.get("discount") or 0), int(p["discount"])
                of, nf = old.get("final"), p["final"]
                meta = dict(discount=nd, old_discount=od,
                            old_text=old.get("final_text") or "", new_text=p["final_text"],
                            initial_text=p["initial_text"], currency=p["currency"],
                            old_final=of, new_final=nf)
                if nd > od:
                    text = (f"Было {old.get('final_text')}, стало {p['final_text']}"
                            if of is not None else f"Сейчас {p['final_text']} вместо {p['initial_text']}")
                    log_event("sale", f"Скидка {nd}% на «{g['name']}»", text, g, meta)
                elif nd == 0 and od > 0:
                    log_event("sale_end", f"Скидка на «{g['name']}» закончилась",
                              f"Цена вернулась к {p['final_text']}", g, meta)
                elif of is not None and nf < of:
                    log_event("price", f"«{g['name']}» подешевела",
                              f"{old.get('final_text')} → {p['final_text']}", g, meta)
                elif of is not None and nf > of:
                    log_event("price", f"«{g['name']}» подорожала",
                              f"{old.get('final_text')} → {p['final_text']}", g, meta)
            time.sleep(0.25)
        save_store(GAMES)
        PRICE_STATE["last"] = time.time()
    except Exception as e:
        print("price worker:", e)
    finally:
        PRICE_STATE["running"] = False


# ---------------- хранилище игр ----------------
def load_cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            c = json.load(f)
        if time.time() - c.get("timestamp", 0) <= CACHE_TTL:
            return c.get("games")
    except Exception:
        pass
    return None


def blank_game(gid, name):
    d = DEFAULTS.get(gid, {})
    rmin, rrec = FALLBACK_REQ.get(gid, ("", ""))
    return dict(id=gid, name=name, cover="", cover_alt="", rating=0, year="----", genres="Игра",
                my_rating=d.get("my", 8), description=d.get("desc", ""), pros=d.get("pros", []),
                quote=d.get("quote", ""), req_min=rmin, req_rec=rrec,
                req_source="справочник" if rmin else "", req_updated="",
                steam_appid=None, rawg_id=None, price=None)


def seed_games():
    cached = load_cache() or []
    by_name = {g.get("name", "").lower(): g for g in cached}
    games = []
    for item in SEED:
        info = by_name.get(item["query"].lower()) or rawg_search(item["query"], precise=True) or {}
        gid = item["slug"]
        g = blank_game(gid, info.get("name") or item["query"])
        g["rawg_id"] = info.get("rawg_id")
        g["steam_appid"] = item["steam"]
        g["cover"] = steam_cover(item["steam"]) or info.get("cover", "")
        g["cover_alt"] = info.get("cover", "") or steam_header(item["steam"])
        g["rating"] = info.get("rating", 0)
        g["year"] = info.get("year") or ("2005" if gid == "resident-evil-4-2005" else "----")
        g["genres"] = info.get("genres") or "Игра"
        games.append(g)
    return games


def heal(games):
    changed = False
    fixed = []
    for g in games:
        gid = g.get("id") or slugify(g.get("name", ""))
        if gid in ("resident-evil-4", "resident-evil-4-remake") and str(g.get("year")) != "2005":
            info = rawg_search("Resident Evil 4 (2005)", precise=True) or {}
            d = DEFAULTS["resident-evil-4-2005"]
            rmin, rrec = FALLBACK_REQ["resident-evil-4-2005"]
            g.update(id="resident-evil-4-2005", name=info.get("name") or "Resident Evil 4 (2005)",
                     year="2005", steam_appid=254700, rawg_id=info.get("rawg_id"),
                     cover=steam_cover(254700), cover_alt=info.get("cover", "") or steam_header(254700),
                     genres=info.get("genres") or "Action, Adventure",
                     rating=info.get("rating") or g.get("rating", 0),
                     my_rating=d["my"], description=d["desc"], pros=list(d["pros"]), quote=d["quote"],
                     req_min=rmin, req_rec=rrec, req_source="справочник")
            gid = g["id"]; changed = True
        base = blank_game(gid, g.get("name", ""))
        for k, v in base.items():
            if k not in g:
                g[k] = v; changed = True
        d = DEFAULTS.get(gid, {})
        if not (g.get("description") or "").strip():
            g["description"] = d.get("desc") or f"«{g.get('name')}» — игра с моей полки."
            if d.get("my") is not None:
                g["my_rating"] = d["my"]
            changed = True
        if not g.get("pros") and d.get("pros"):
            g["pros"] = list(d["pros"]); changed = True
        if not g.get("quote") and d.get("quote"):
            g["quote"] = d["quote"]; changed = True
        rmin, rrec = FALLBACK_REQ.get(gid, ("", ""))
        if not (g.get("req_min") or "").strip() and rmin:
            g["req_min"] = rmin; g["req_rec"] = g.get("req_rec") or rrec
            g["req_source"] = g.get("req_source") or "справочник"; changed = True
        if g.get("req_source") == "справочник" and rmin and g.get("req_min") != rmin:
            g["req_min"] = rmin; g["req_rec"] = rrec; changed = True
        if not g.get("steam_appid"):
            known = next((s["steam"] for s in SEED if s["slug"] == gid), None)
            if known:
                g["steam_appid"] = known; changed = True
        if g.get("steam_appid") and ("media.rawg.io" in (g.get("cover") or "") or not g.get("cover")):
            g["cover_alt"] = g.get("cover") or g.get("cover_alt") or steam_header(g["steam_appid"])
            g["cover"] = steam_cover(g["steam_appid"]); changed = True
        if not g.get("cover_alt"):
            g["cover_alt"] = steam_header(g.get("steam_appid")); changed = True
        try:
            g["my_rating"] = max(0, min(10, round(float(g.get("my_rating", 8)), 1)))
        except (TypeError, ValueError):
            g["my_rating"] = 8; changed = True
        fixed.append(g)
    return fixed, changed


def load_store():
    if os.path.exists(STORE_FILE):
        try:
            with open(STORE_FILE, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and data:
                data, changed = heal(data)
                if changed:
                    save_store(data)
                return data
        except Exception:
            pass
    games, _ = heal(seed_games())
    save_store(games)
    return games


def save_store(games):
    with STORE_LOCK:
        tmp = STORE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(games, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STORE_FILE)


GAMES = load_store()


# ---------------- лента событий ----------------
def load_events():
    try:
        with open(EVENTS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data[:EVENTS_LIMIT]
    except Exception:
        pass
    return []


def save_events():
    with EVENTS_LOCK:
        tmp = EVENTS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(EVENTS, f, ensure_ascii=False, indent=2)
        os.replace(tmp, EVENTS_FILE)


EVENTS = load_events()


def log_event(kind, title, text="", game=None, meta=None):
    e = dict(id="e" + uuid.uuid4().hex[:10], ts=time.time(), kind=kind,
             title=title, text=text, meta=meta or {}, read=False,
             game_id=None, game_name=None, cover=None, cover_alt=None, steam_appid=None)
    if game:
        e.update(game_id=game.get("id"), game_name=game.get("name"),
                 cover=game.get("cover"), cover_alt=game.get("cover_alt"),
                 steam_appid=game.get("steam_appid"))
    EVENTS.insert(0, e)
    del EVENTS[EVENTS_LIMIT:]
    save_events()
    return e


def unread_count():
    return sum(1 for e in EVENTS if not e.get("read"))


def plural(n, one, few, many):
    n = abs(int(n)) % 100
    n1 = n % 10
    if 10 < n < 20:
        return many
    if 1 < n1 < 5:
        return few
    return one if n1 == 1 else many


def human_ago(ts):
    d = max(0, int(time.time() - ts))
    if d < 60:
        return "только что"
    if d < 3600:
        m = d // 60
        return f"{m} {plural(m, 'минуту', 'минуты', 'минут')} назад"
    if d < 86400:
        h = d // 3600
        return f"{h} {plural(h, 'час', 'часа', 'часов')} назад"
    if d < 86400 * 7:
        n = d // 86400
        return f"{n} {plural(n, 'день', 'дня', 'дней')} назад"
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y")


def decorate(e):
    out = dict(e)
    out["ago"] = human_ago(e.get("ts", 0))
    out["when"] = datetime.fromtimestamp(e.get("ts", 0)).strftime("%d.%m.%Y %H:%M")
    out["label"] = KIND_LABELS.get(e.get("kind"), "Событие")
    return out


def sales_list():
    out = []
    for g in GAMES:
        p = g.get("price") or {}
        if p and not p.get("free") and int(p.get("discount") or 0) > 0:
            out.append(dict(id=g["id"], name=g["name"], cover=g.get("cover"),
                            cover_alt=g.get("cover_alt"), steam_appid=g.get("steam_appid"),
                            my_rating=g.get("my_rating"), price=p))
    out.sort(key=lambda x: -int(x["price"]["discount"]))
    return out


def news_payload():
    return dict(events=[decorate(e) for e in EVENTS], unread=unread_count(),
                sales=sales_list(), total=len(EVENTS),
                checked=sum(1 for g in GAMES if g.get("price")),
                status=dict(running=PRICE_STATE["running"], checked=PRICE_STATE["checked"],
                            total=PRICE_STATE["total"], last=PRICE_STATE["last"]))


def game_diff(before, after):
    changed = []
    for k, label in FIELD_LABELS.items():
        a, b = before.get(k), after.get(k)
        if k == "pros":
            a, b = list(a or []), list(b or [])
        if k in ("rating", "my_rating"):
            try:
                a, b = float(a or 0), float(b or 0)
            except (TypeError, ValueError):
                pass
        if a != b:
            changed.append(label)
    return changed


# ---------------- вспомогательное ----------------
def find_game(gid):
    for g in GAMES:
        if g["id"] == gid or g["name"].lower() == gid.lower().replace("-", " "):
            return g
    return None


def find_by_match(m):
    for g in GAMES:
        if m in g["name"].lower():
            return g
    return None


def genre_tokens(g):
    return {t.strip().lower() for t in (g.get("genres") or "").split(",") if t.strip()}


def similar_to(g, limit=3):
    """Похожие игры считает C++-модуль; если он недоступен — резервный Python."""
    try:
        return rec.similar_games(GAMES, g["id"], limit)
    except Exception as e:
        print("recommender:", e)
        base = genre_tokens(g)
        scored = []
        for o in GAMES:
            if o["id"] == g["id"]:
                continue
            scored.append((len(base & genre_tokens(o)), o.get("my_rating", 0), o))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [x[2] for x in scored[:limit]]


def apply_steam(g):
    appid = g.get("steam_appid")
    if not appid:
        appid = rawg_steam_appid(g.get("rawg_id"))
        if not appid:
            info = rawg_search(g["name"], precise=True) or {}
            g["rawg_id"] = g.get("rawg_id") or info.get("rawg_id")
            appid = rawg_steam_appid(g.get("rawg_id"))
    if not appid:
        return False
    data = steam_fetch(appid)
    if not data:
        return False
    before = (g.get("req_min"), g.get("req_rec"))
    g["steam_appid"] = int(appid)
    if data["minimum"]:
        g["req_min"] = data["minimum"]
    if data["recommended"]:
        g["req_rec"] = data["recommended"]
    g["req_source"] = "Steam"
    g["req_updated"] = date.today().strftime("%d.%m.%Y")
    if not g.get("cover") or "media.rawg.io" in g["cover"]:
        g["cover_alt"] = g.get("cover") or data["header"]
        g["cover"] = steam_cover(appid)
    save_store(GAMES)
    if before != (g.get("req_min"), g.get("req_rec")):
        log_event("steam", f"Системные требования «{g['name']}» обновлены",
                  "Данные получены из Steam Store API", g,
                  dict(fields=["мин. требования", "рек. требования"]))
    return True


@app.context_processor
def inject():
    def ver(name):
        try:
            return int(os.path.getmtime(os.path.join(app.static_folder, name)))
        except OSError:
            return 1
    return dict(is_admin=session.get("admin", False), css_ver=ver("style.css"),
                js_ver=ver("main.js"), unread_events=unread_count())


def admin_required(f):
    @wraps(f)
    def w(*a, **kw):
        if not session.get("admin"):
            return jsonify(error="Нужен вход редактора"), 401
        return f(*a, **kw)
    return w


def parse_appid(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    m = re.search(r"/app/(\d+)", s)
    if m:
        return int(m.group(1))
    return int(s) if s.isdigit() else None


def clean_game(data, base=None):
    g = dict(base) if base else {}
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("Название обязательно")
    g["name"] = name
    for k in ("genres", "year", "description", "quote", "req_min", "req_rec"):
        if k in data:
            g[k] = (data.get(k) or "").strip()
    cover = (data.get("cover") or "").strip()
    g["cover"] = cover if cover.startswith(("http://", "https://")) else ""
    alt = (data.get("cover_alt") or "").strip()
    g["cover_alt"] = alt if alt.startswith(("http://", "https://")) else g.get("cover_alt", "")
    try:
        g["rating"] = round(float(data.get("rating", g.get("rating", 0))), 2)
    except (TypeError, ValueError):
        g["rating"] = 0
    try:
        g["my_rating"] = max(0, min(10, round(float(data.get("my_rating", g.get("my_rating", 8))), 1)))
    except (TypeError, ValueError):
        g["my_rating"] = 8
    pros = data.get("pros")
    if isinstance(pros, str):
        pros = [p.strip() for p in pros.splitlines() if p.strip()]
    if isinstance(pros, list):
        g["pros"] = [str(p).strip() for p in pros if str(p).strip()]
    if "steam" in data:
        g["steam_appid"] = parse_appid(data.get("steam"))
    if g.get("req_source") == "Steam" and ("req_min" in data or "req_rec" in data):
        g["req_source"] = "вручную"
        g["req_updated"] = date.today().strftime("%d.%m.%Y")
    g.setdefault("pros", [])
    for k, v in (("description", ""), ("quote", ""), ("req_min", ""), ("req_rec", ""),
                 ("genres", "Игра"), ("year", "----"), ("req_source", ""), ("req_updated", ""),
                 ("steam_appid", None), ("rawg_id", None), ("cover_alt", ""), ("price", None)):
        g.setdefault(k, v)
    return g


def char_image(slug):
    for ext in CHAR_EXTS:
        p = os.path.join(CHAR_DIR, f"{slug}.{ext}")
        if os.path.exists(p):
            return url_for("static", filename=f"images/characters/{slug}.{ext}", v=int(os.path.getmtime(p)))
    return None


# ---------------- страницы ----------------
@app.route('/')
def home():
    featured = sorted(GAMES, key=lambda g: -g["my_rating"])[:3]
    genres = sorted({t.strip() for g in GAMES for t in g["genres"].split(",") if t.strip()})
    avg = round(sum(g["my_rating"] for g in GAMES) / len(GAMES), 1) if GAMES else 0
    slides = []
    for c in CHARACTERS:
        g = find_by_match(c["match"])
        slides.append(dict(slug=c["slug"], name=c["name"], kicker=c["kicker"], quote=c["quote"],
                           acc=c["acc"], img=char_image(c["slug"]),
                           cover=g["cover"] if g else "", cover_alt=g.get("cover_alt", "") if g else "",
                           game_name=g["name"] if g else c["kicker"],
                           review_url=url_for("review", game_id=g["id"]) if g else url_for("catalog")))
    return render_template('index.html', slides=slides, featured=featured,
                           stats=dict(count=len(GAMES), genres=len(genres), avg=avg))


@app.route('/catalog')
def catalog():
    genres = sorted({t.strip() for g in GAMES for t in g["genres"].split(",") if t.strip()})
    return render_template('catalog.html', games=GAMES, genres=genres)


@app.route('/review/<game_id>')
def review(game_id):
    g = find_game(game_id)
    if not g:
        abort(404)
    if g.get("req_source") != "Steam" and (g.get("steam_appid") or g.get("rawg_id")):
        try:
            apply_steam(g)
        except Exception as e:
            print("steam auto:", e)
    similar = similar_to(g)
    return render_template('review.html', game=g, similar=similar,
                           specs_min=spec_summary(g.get("req_min", "")),
                           specs_rec=spec_summary(g.get("req_rec", "")),
                           engine=rec.engine_info())


@app.route('/news')
def news():
    if time.time() - PRICE_STATE["last"] > PRICE_TTL and not PRICE_STATE["running"]:
        check_prices_async()
    payload = news_payload()
    return render_template('news.html', **payload)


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
            msg = Message(subject=f"🎮 Новая заявка: {game_name}",
                          sender=app.config['MAIL_USERNAME'],
                          recipients=[app.config['MAIL_USERNAME']])
            msg.body = (f"Новая заявка на добавление игры в каталог GameVault!\n\n"
                        f"Игра: {game_name}\nИмя: {user_name}\nEmail: {user_email}\n\n"
                        f"— отправлено через форму на сайте GameVault")
            mail.send(msg)
            log_event("create", f"Заявка на игру «{game_name}»",
                      f"Предложил(а) {user_name} ({user_email})", None,
                      dict(fields=["письмо отправлено на почту"]))
            flash("✅ Спасибо! Твоя заявка отправлена. Я рассмотрю её и добавлю игру в каталог.", "success")
        except Exception as e:
            print("Ошибка отправки письма:", e)
            flash("❌ Произошла ошибка при отправке. Попробуй позже.", "error")
        return redirect(url_for('contacts'))
    return render_template('contacts.html')


@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if session.get("admin"):
        return redirect(url_for('catalog'))
    if request.method == 'POST':
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            flash("Режим редактирования включён.", "success")
            return redirect(url_for('catalog'))
        flash("Неверный пароль.", "error")
    return render_template('admin_login.html')


@app.route('/admin/logout')
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for('home'))


@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404


# ---------------- API каталога ----------------
@app.route('/api/games')
def api_games():
    return jsonify(GAMES)


@app.route('/api/games', methods=['POST'])
@admin_required
def api_game_create():
    try:
        g = clean_game(request.get_json(force=True))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    gid = slugify(g["name"]); base = gid; n = 2
    while find_game(gid):
        gid = f"{base}-{n}"; n += 1
    g["id"] = gid
    if not g["description"]:
        g["description"] = f"«{g['name']}» — новая игра на моей полке."
    GAMES.insert(0, g)
    save_store(GAMES)
    log_event("create", f"На полку добавлена «{g['name']}»",
              f"{g.get('genres') or 'Игра'} · {g.get('year')} · моя оценка {g.get('my_rating')}/10",
              g, dict(fields=["название", "жанры", "год выпуска", "моя оценка"]))
    return jsonify(g), 201


@app.route('/api/games/<gid>', methods=['POST'])
@admin_required
def api_game_update(gid):
    g = find_game(gid)
    if not g:
        return jsonify(error="Игра не найдена"), 404
    before = dict(g)
    try:
        updated = clean_game(request.get_json(force=True), base=g)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    updated["id"] = g["id"]
    GAMES[GAMES.index(g)] = updated
    save_store(GAMES)
    fields = game_diff(before, updated)
    if fields:
        log_event("update", f"Обновлены данные «{updated['name']}»",
              "Изменено: " + ", ".join(fields), updated, dict(fields=fields))
    return jsonify(updated)


@app.route('/api/games/<gid>', methods=['DELETE'])
@admin_required
def api_game_delete(gid):
    g = find_game(gid)
    if not g:
        return jsonify(error="Игра не найдена"), 404
    idx = GAMES.index(g)
    snapshot = dict(g)
    GAMES.pop(idx)
    save_store(GAMES)
    log_event("delete", f"«{g['name']}» удалена с полки",
              "Игру можно восстановить из этого события", snapshot, dict(index=idx))
    return jsonify(game=snapshot, index=idx)


@app.route('/api/games/restore', methods=['POST'])
@admin_required
def api_game_restore():
    data = request.get_json(force=True)
    g, idx = data.get("game"), int(data.get("index", 0))
    if not g or find_game(g.get("id", "")):
        return jsonify(error="Нельзя восстановить"), 400
    GAMES.insert(max(0, min(idx, len(GAMES))), g)
    save_store(GAMES)
    log_event("restore", f"«{g['name']}» возвращена на полку", "Удаление отменено", g)
    return jsonify(g), 201


@app.route('/api/games/bulk-delete', methods=['POST'])
@admin_required
def api_bulk_delete():
    ids = request.get_json(force=True).get("ids", [])
    removed = []
    for gid in ids:
        g = find_game(gid)
        if g:
            removed.append({"game": dict(g), "index": GAMES.index(g)})
            GAMES.remove(g)
    removed.sort(key=lambda x: x["index"])
    save_store(GAMES)
    if removed:
        names = [r["game"]["name"] for r in removed]
        shown = ", ".join(names[:4]) + (f" и ещё {len(names) - 4}" if len(names) > 4 else "")
        log_event("bulk_delete", f"Удалено игр: {len(removed)}", shown, None,
                  dict(count=len(removed), names=names))
    return jsonify(removed=removed)


@app.route('/api/games/bulk-restore', methods=['POST'])
@admin_required
def api_bulk_restore():
    items = request.get_json(force=True).get("items", [])
    restored = []
    for it in sorted(items, key=lambda x: int(x.get("index", 0))):
        g = it.get("game")
        if g and not find_game(g.get("id", "")):
            GAMES.insert(max(0, min(int(it.get("index", 0)), len(GAMES))), g)
            restored.append(g["name"])
    save_store(GAMES)
    if restored:
        log_event("restore", f"Восстановлено игр: {len(restored)}", ", ".join(restored[:4]))
    return jsonify(GAMES)


@app.route('/api/games/reorder', methods=['POST'])
@admin_required
def api_reorder():
    ids = request.get_json(force=True).get("ids", [])
    order = {gid: i for i, gid in enumerate(ids)}
    GAMES.sort(key=lambda g: order.get(g["id"], len(order)))
    save_store(GAMES)
    return jsonify(ok=True)


@app.route('/api/games/<gid>/steam', methods=['POST'])
@admin_required
def api_game_steam(gid):
    g = find_game(gid)
    if not g:
        return jsonify(error="Игра не найдена"), 404
    payload = request.get_json(silent=True) or {}
    appid = parse_appid(payload.get("steam")) or g.get("steam_appid")
    if appid:
        g["steam_appid"] = int(appid)
    if not apply_steam(g):
        return jsonify(error="Steam не отдал требования. Укажи appid или ссылку на игру в Steam."), 404
    return jsonify(g)


@app.route('/api/steam/sync', methods=['POST'])
@admin_required
def api_steam_sync():
    ok, fail = 0, 0
    for g in GAMES:
        try:
            if apply_steam(g):
                ok += 1
            else:
                fail += 1
        except Exception:
            fail += 1
    return jsonify(ok=ok, fail=fail, games=GAMES)


@app.route('/api/rawg')
@admin_required
def api_rawg():
    q = request.args.get("q", "").strip()
    info = rawg_search(q) if q else None
    if info:
        info["steam"] = rawg_steam_appid(info.get("rawg_id"))
    return jsonify(info) if info else (jsonify(error="Не найдено в RAWG"), 404)


@app.route('/api/character/<slug>', methods=['POST'])
@admin_required
def api_character_upload(slug):
    char = next((c for c in CHARACTERS if c["slug"] == slug), None)
    if not char:
        return jsonify(error="Неизвестный персонаж"), 404
    f = request.files.get("file")
    if not f or not f.filename or "." not in f.filename:
        return jsonify(error="Файл не выбран"), 400
    ext = f.filename.rsplit(".", 1)[-1].lower()
    if ext not in CHAR_EXTS:
        return jsonify(error="Нужен PNG, WEBP или JPG"), 400
    for e in CHAR_EXTS:
        old = os.path.join(CHAR_DIR, f"{slug}.{e}")
        if os.path.exists(old):
            os.remove(old)
    f.save(os.path.join(CHAR_DIR, f"{slug}.{ext}"))
    g = find_by_match(char["match"])
    log_event("character", f"Обновлён портрет: {char['name']}",
              f"Персонаж игры «{char['kicker']}» на главной странице", g)
    return jsonify(url=char_image(slug))


@app.route('/api/character/<slug>', methods=['DELETE'])
@admin_required
def api_character_remove(slug):
    for e in CHAR_EXTS:
        p = os.path.join(CHAR_DIR, f"{slug}.{e}")
        if os.path.exists(p):
            os.remove(p)
    return jsonify(ok=True)


# ---------------- API ленты событий ----------------
@app.route('/api/events')
def api_events():
    return jsonify(news_payload())


@app.route('/api/events/read', methods=['POST'])
def api_events_read():
    data = request.get_json(silent=True) or {}
    if data.get("all"):
        for e in EVENTS:
            e["read"] = True
    else:
        ids = set(data.get("ids") or [])
        for e in EVENTS:
            if e["id"] in ids:
                e["read"] = True
    save_events()
    return jsonify(unread=unread_count())


@app.route('/api/events/<eid>', methods=['DELETE'])
@admin_required
def api_event_delete(eid):
    global EVENTS
    EVENTS = [e for e in EVENTS if e["id"] != eid]
    save_events()
    return jsonify(ok=True, unread=unread_count())


@app.route('/api/events/clear', methods=['POST'])
@admin_required
def api_events_clear():
    global EVENTS
    EVENTS = []
    save_events()
    return jsonify(ok=True, unread=0)


@app.route('/api/prices/check', methods=['POST'])
@admin_required
def api_prices_check():
    started = check_prices_async()
    return jsonify(started=started, status=dict(running=PRICE_STATE["running"],
                                               checked=PRICE_STATE["checked"],
                                               total=PRICE_STATE["total"]))


# ---------------- подбор игр (ядро на C++) ----------------
PICK_PRESETS = [
    dict(title="Хоррор-вечер", icon="👻", genres=["Horror"], minimum=0),
    dict(title="Интерактивное кино", icon="🎬", genres=["Adventure"], minimum=8),
    dict(title="Только шедевры", icon="🏆", genres=[], minimum=9.5),
    dict(title="Что-то лёгкое", icon="🌿", genres=["Casual"], minimum=0),
]


def catalog_genres():
    return sorted({t.strip() for g in GAMES
                   for t in (g.get("genres") or "").split(",") if t.strip()})


@app.route('/pick')
def pick():
    genres = catalog_genres()
    presets = [p for p in PICK_PRESETS if all(x in genres for x in p["genres"])]
    results = rec.pick_games(GAMES, [], 0, 6)
    return render_template('pick.html', genres=genres, presets=presets,
                           results=results, engine=rec.engine_info(), total=len(GAMES))


@app.route('/api/pick')
def api_pick():
    genres = [g.strip() for g in request.args.get("genres", "").split(",") if g.strip()]
    try:
        minimum = max(0.0, min(10.0, float(request.args.get("min", 0))))
    except ValueError:
        minimum = 0.0
    try:
        k = max(1, min(12, int(request.args.get("k", 6))))
    except ValueError:
        k = 6
    items = rec.pick_games(GAMES, genres, minimum, k)
    return jsonify(games=items, engine=rec.engine_info(), total=len(GAMES),
                   query=dict(genres=genres, min=minimum, k=k))


if __name__ == '__main__':
    app.run(debug=True)