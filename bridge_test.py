"""
bridge_test.py — проверка моста Python ↔ C++ на реальном каталоге games.json.

1) Сверяет результаты C++ и резервной Python-реализации (должны совпадать).
2) Замеряет время работы обеих реализаций.
3) Пишет отчёт в bridge_report.txt (UTF-8) — доказательство для отчёта по практике.
"""

import json
import os
import time

import recommender as rec

BASE = os.path.dirname(os.path.abspath(__file__))
ROUNDS = 20


def load_games():
    with open(os.path.join(BASE, "games.json"), encoding="utf-8") as f:
        return json.load(f)


def main():
    games = load_games()
    lines = []

    def say(text=""):
        print(text)
        lines.append(text)

    say("=== Проверка моста Python <-> C++ (GameVault) ===")
    say(f"Игр в каталоге: {len(games)}")
    say(f"Модуль C++: {rec.EXE_PATH}")
    say(f"Модуль найден: {'да' if rec.available() else 'НЕТ (работает резервный Python)'}")
    say()

    if not rec.available():
        say("Сначала собери модуль: g++ -std=c++17 -O2 -static -o cpp_module/gamevault.exe cpp_module/recommender.cpp")
        return 1

    mismatches = 0

    say("--- Режим similar: сверка C++ и Python по каждой игре ---")
    for g in games:
        cpp = rec._run_cpp(rec._payload(games, "similar", g["id"], 3, 0))
        py = rec._py_similar(games, g["id"], 3)
        cpp_ids = [x[0] for x in (cpp or [])]
        py_ids = [x[0] for x in py]
        same = cpp_ids == py_ids
        if not same:
            mismatches += 1
        say(f"[{'OK' if same else 'FAIL'}] {g['name']}: {', '.join(cpp_ids) or '—'}")
        if not same:
            say(f"       Python дал: {', '.join(py_ids) or '—'}")

    say()
    say("--- Режим pick: сверка на наборах жанров ---")
    for genres, minimum in [(["Action"], 0), (["Adventure"], 8), (["Horror"], 0), (["Strategy", "Casual"], 0), ([], 9)]:
        label = ",".join(genres) if genres else "любой жанр"
        cpp = rec._run_cpp(rec._payload(games, "pick", label if genres else "*", 6, minimum))
        py = rec._py_pick(games, genres, minimum, 6)
        cpp_ids = [x[0] for x in (cpp or [])]
        py_ids = [x[0] for x in py]
        same = cpp_ids == py_ids
        if not same:
            mismatches += 1
        say(f"[{'OK' if same else 'FAIL'}] жанры={label}, мин.оценка={minimum}: {len(cpp_ids)} игр")

    say()
    say(f"--- Производительность ({ROUNDS} прогонов, каталог {len(games)} игр) ---")

    target = games[0]["id"]
    payload = rec._payload(games, "similar", target, 3, 0)

    t0 = time.perf_counter()
    for _ in range(ROUNDS):
        rec._run_cpp(payload)
    cpp_ms = (time.perf_counter() - t0) * 1000 / ROUNDS

    t0 = time.perf_counter()
    for _ in range(ROUNDS):
        rec._py_similar(games, target, 3)
    py_ms = (time.perf_counter() - t0) * 1000 / ROUNDS

    say(f"C++ (запуск процесса + расчёт): {cpp_ms:.3f} мс на запрос")
    say(f"Python (только расчёт):        {py_ms:.3f} мс на запрос")
    say("Примечание: в время C++ входит запуск процесса и обмен по pipes,")
    say("          поэтому на малом каталоге накладные расходы заметны.")

    say()
    say(f"=== Итого расхождений между C++ и Python: {mismatches} ===")

    with open(os.path.join(BASE, "bridge_report.txt"), "w", encoding="utf-8") as f:
        f.write("\ufeff" + "\n".join(lines) + "\n")
    print("\nОтчёт сохранён: bridge_report.txt")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())