"""
recommender.py — мост между веб-сервером (Python) и вычислительным ядром (C++).

Python превращает каталог игр в текстовый протокол, передаёт его в stdin
программы cpp_module/gamevault.exe и разбирает ответ из stdout.

Если exe не собран или недоступен — работает резервная реализация того же
алгоритма на Python, поэтому сайт не ломается. Это же позволяет сравнить
производительность двух реализаций (этап «Оптимизация»).
"""

import os
import re
import subprocess
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXE_PATH = os.path.join(BASE_DIR, "cpp_module", "gamevault.exe")
TIMEOUT = 5.0

W_GENRE, W_RATING, W_YEAR = 0.6, 0.3, 0.1
PICK_W_GENRE, PICK_W_RATING = 0.7, 0.3
YEAR_SPAN, MAX_RATING = 20, 10.0

_state = {"engine": "python", "ms": 0.0}


def engine_info():
    """Какой движок считал последним и за сколько миллисекунд."""
    return {
        "engine": _state["engine"],
        "ms": round(_state["ms"], 3),
        "exe": EXE_PATH,
        "exe_exists": os.path.isfile(EXE_PATH),
    }


def available():
    return os.path.isfile(EXE_PATH)


# ---------- подготовка данных ----------

def _genres(raw):
    parts = [p.strip().lower() for p in str(raw or "").split(",")]
    return sorted({p for p in parts if p})


def _year(value):
    m = re.search(r"\d{4}", str(value or ""))
    return int(m.group(0)) if m else 0


def _rating(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clean(text):
    return str(text or "").replace("|", "/").replace("\n", " ").replace("\r", " ").strip()


def _payload(games, mode, param, k, min_rating):
    lines = [f"{mode}|{_clean(param) or '*'}|{int(k)}|{float(min_rating)}", str(len(games))]
    for g in games:
        lines.append("|".join([
            _clean(g.get("id")),
            _clean(g.get("name")),
            _clean(g.get("genres")),
            str(_rating(g.get("my_rating"))),
            str(_year(g.get("year"))),
        ]))
    return "\n".join(lines) + "\n"


# ---------- вызов C++ ----------

def _run_cpp(payload):
    if not available():
        return None
    try:
        proc = subprocess.run(
            [EXE_PATH],
            input=payload.encode("utf-8"),
            capture_output=True,
            timeout=TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    lines = [l.strip() for l in proc.stdout.decode("utf-8", errors="replace").splitlines() if l.strip()]
    if not lines:
        return None
    try:
        count = int(lines[0])
    except ValueError:
        return None
    out = []
    for line in lines[1:1 + count]:
        parts = line.split("|")
        if len(parts) < 2:
            continue
        try:
            out.append((parts[0].strip(), float(parts[1])))
        except ValueError:
            continue
    return out


# ---------- резервная реализация на Python (тот же алгоритм) ----------

def _jaccard(a, b):
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    union = len(sa | sb)
    return len(sa & sb) / union if union else 0.0


def _rating_closeness(a, b):
    return 1.0 - min(abs(a - b) / MAX_RATING, 1.0)


def _year_closeness(a, b):
    if a <= 0 or b <= 0:
        return 0.5
    return 1.0 - min(abs(a - b), YEAR_SPAN) / YEAR_SPAN


def _order(rows):
    """rows: list of (id, score, rating, name). Единый порядок с C++."""
    return sorted(rows, key=lambda r: (-round(r[1], 9), -r[2], r[3], r[0]))


def _py_similar(games, target_id, k):
    target = next((g for g in games if str(g.get("id", "")).lower() == str(target_id).lower()), None)
    if target is None or k <= 0:
        return []
    tg, tr, ty = _genres(target.get("genres")), _rating(target.get("my_rating")), _year(target.get("year"))
    rows = []
    for g in games:
        if g.get("id") == target.get("id"):
            continue
        score = (W_GENRE * _jaccard(tg, _genres(g.get("genres")))
                 + W_RATING * _rating_closeness(tr, _rating(g.get("my_rating")))
                 + W_YEAR * _year_closeness(ty, _year(g.get("year"))))
        rows.append((g.get("id"), score, _rating(g.get("my_rating")), str(g.get("name", ""))))
    return [(r[0], r[1]) for r in _order(rows)[:k]]


def _py_pick(games, genres, min_rating, k):
    if k <= 0:
        return []
    pref = _genres(",".join(genres) if isinstance(genres, (list, tuple)) else genres)
    rows = []
    for g in games:
        rating = _rating(g.get("my_rating"))
        if rating < min_rating - 1e-9:
            continue
        match = 1.0
        if pref:
            common = set(pref) & set(_genres(g.get("genres")))
            if not common:
                continue
            match = len(common) / len(pref)
        score = PICK_W_GENRE * match + PICK_W_RATING * (rating / MAX_RATING)
        rows.append((g.get("id"), score, rating, str(g.get("name", ""))))
    return [(r[0], r[1]) for r in _order(rows)[:k]]


# ---------- публичный API ----------

def similar(games, target_id, k=3):
    """Список (id, score) — игры, похожие на указанную."""
    started = time.perf_counter()
    result = _run_cpp(_payload(games, "similar", target_id, k, 0))
    engine = "cpp"
    if result is None:
        result = _py_similar(games, target_id, k)
        engine = "python"
    _state["engine"] = engine
    _state["ms"] = (time.perf_counter() - started) * 1000
    return result


def pick(games, genres, min_rating=0.0, k=6):
    """Список (id, score) — подбор по жанрам и минимальной оценке."""
    param = ",".join(genres) if isinstance(genres, (list, tuple)) else str(genres or "")
    started = time.perf_counter()
    result = _run_cpp(_payload(games, "pick", param or "*", k, min_rating))
    engine = "cpp"
    if result is None:
        result = _py_pick(games, genres, min_rating, k)
        engine = "python"
    _state["engine"] = engine
    _state["ms"] = (time.perf_counter() - started) * 1000
    return result


def similar_games(games, target_id, k=3):
    """То же, но сразу готовые словари игр с полем score — удобно для шаблонов."""
    by_id = {g.get("id"): g for g in games}
    out = []
    for gid, score in similar(games, target_id, k):
        g = by_id.get(gid)
        if g:
            item = dict(g)
            item["score"] = round(score, 4)
            out.append(item)
    return out


def pick_games(games, genres, min_rating=0.0, k=6):
    by_id = {g.get("id"): g for g in games}
    out = []
    for gid, score in pick(games, genres, min_rating, k):
        g = by_id.get(gid)
        if g:
            item = dict(g)
            item["score"] = round(score, 4)
            out.append(item)
    return out