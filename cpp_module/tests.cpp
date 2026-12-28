// tests.cpp — модульные тесты алгоритма (белый ящик).
// Сборка: g++ -std=c++17 -O2 -Wall -Wextra -static -o tests.exe tests.cpp
#include "recommender.hpp"
#include <iostream>

#ifdef _WIN32
#include <windows.h>
#endif

static int passed = 0;
static int failed = 0;

static void check(bool ok, const std::string& name) {
    if (ok) { ++passed; std::cout << "[ OK ] " << name << "\n"; }
    else    { ++failed; std::cout << "[FAIL] " << name << "\n"; }
}

static bool near(double a, double b) { return std::fabs(a - b) < 1e-6; }

static gv::Game make(const std::string& id, const std::string& name,
                     const std::string& genres, double rating, int year) {
    gv::Game g;
    g.id = id; g.name = name;
    g.genres = gv::normalizeGenres(genres);
    g.rating = rating; g.year = year;
    return g;
}

int main() {
    #ifdef _WIN32
    SetConsoleOutputCP(65001); // говорим консоли: вывод будет в UTF-8
#endif
    std::cout << "=== Модульные тесты GameVault Recommender ===\n\n";

    // --- нормализация жанров ---
    const std::vector<std::string> g1 = gv::normalizeGenres(" Action , action , RPG ");
    check(g1.size() == 2, "жанры: дубликаты и регистр убраны");
    check(g1[0] == "action" && g1[1] == "rpg", "жанры: отсортированы и в нижнем регистре");
    check(gv::normalizeGenres("  ").empty(), "жанры: пустая строка даёт пустое множество");

    // --- коэффициент Жаккара ---
    const std::vector<std::string> a = gv::normalizeGenres("action,adventure");
    const std::vector<std::string> b = gv::normalizeGenres("adventure,action");
    const std::vector<std::string> c = gv::normalizeGenres("action,rpg");
    const std::vector<std::string> d = gv::normalizeGenres("horror");
    check(near(gv::genreSimilarity(a, b), 1.0), "Жаккар: одинаковые множества = 1");
    check(near(gv::genreSimilarity(a, d), 0.0), "Жаккар: непересекающиеся = 0");
    check(near(gv::genreSimilarity(a, c), 1.0 / 3.0), "Жаккар: частичное пересечение = 1/3");
    check(near(gv::genreSimilarity(a, {}), 0.0), "Жаккар: пустое множество = 0");

    // --- близость оценок и годов ---
    check(near(gv::ratingCloseness(8, 8), 1.0), "оценки: одинаковые = 1");
    check(near(gv::ratingCloseness(10, 0), 0.0), "оценки: максимальная разница = 0");
    check(near(gv::ratingCloseness(9, 7), 0.8), "оценки: разница 2 = 0.8");
    check(near(gv::yearCloseness(2000, 2000), 1.0), "годы: одинаковые = 1");
    check(near(gv::yearCloseness(2000, 2020), 0.0), "годы: разница 20 = 0");
    check(near(gv::yearCloseness(2000, 2050), 0.0), "годы: разница больше 20 обрезается");
    check(near(gv::yearCloseness(0, 2000), 0.5), "годы: неизвестный год = 0.5");

    // --- похожие игры ---
    std::vector<gv::Game> catalog;
    catalog.push_back(make("a", "Alpha", "action,adventure", 9, 2005));
    catalog.push_back(make("b", "Bravo", "action,adventure", 9, 2005));
    catalog.push_back(make("c", "Charlie", "horror", 5, 2020));

    const std::vector<gv::Result> sim = gv::similarGames(catalog, "a", 3);
    check(sim.size() == 2, "похожие: цель исключена из выдачи");
    check(!sim.empty() && sim[0].id == "b", "похожие: идентичная игра первая");
    check(sim.size() == 2 && near(sim[0].score, 1.0), "похожие: идентичная игра имеет score 1");
    check(sim.size() == 2 && sim[1].id == "c", "похожие: непохожая игра последняя");

    check(gv::similarGames(catalog, "a", 1).size() == 1, "похожие: ограничение k работает");
    check(gv::similarGames(catalog, "a", 100).size() == 2, "похожие: k больше каталога не ломает");
    check(gv::similarGames(catalog, "a", 0).empty(), "похожие: k = 0 даёт пустой результат");
    check(gv::similarGames({}, "a", 3).empty(), "похожие: пустой каталог");
    check(gv::findById(catalog, "nesushhestvuet") == nullptr, "поиск: несуществующий id = nullptr");
    check(gv::findById(catalog, "A") != nullptr, "поиск: id нечувствителен к регистру");

    // --- подбор по жанрам ---
    std::vector<gv::Game> shop;
    shop.push_back(make("x", "Xgame", "action", 9, 2010));
    shop.push_back(make("y", "Ygame", "action", 5, 2012));
    shop.push_back(make("z", "Zgame", "horror", 10, 2020));

    const std::vector<std::string> pref = gv::normalizeGenres("action");
    const std::vector<gv::Result> picked = gv::pickGames(shop, pref, 8.0, 5);
    check(picked.size() == 1 && picked[0].id == "x", "подбор: фильтр по оценке и жанру");

    const std::vector<gv::Result> any = gv::pickGames(shop, {}, 0.0, 2);
    check(any.size() == 2 && any[0].id == "z", "подбор: любой жанр — сортировка по оценке");

    check(gv::pickGames(shop, gv::normalizeGenres("strategy"), 0.0, 5).empty(),
          "подбор: нет совпавших жанров — пусто");
    check(gv::pickGames(shop, pref, 0.0, 0).empty(), "подбор: k = 0 даёт пустой результат");

    // --- детерминированный порядок при равных оценках ---
    std::vector<gv::Game> tie;
    tie.push_back(make("t", "Target", "action", 8, 2000));
    tie.push_back(make("z1", "Zeta",  "action", 8, 2000));
    tie.push_back(make("a1", "Alpha", "action", 8, 2000));
    const std::vector<gv::Result> t1 = gv::similarGames(tie, "t", 2);
    const std::vector<gv::Result> t2 = gv::similarGames(tie, "t", 2);
    check(t1.size() == 2 && t1[0].id == "a1", "равные score: сортировка по названию");
    check(t1.size() == t2.size() && t1[0].id == t2[0].id, "результат детерминирован");

    std::cout << "\n=== Итого: " << passed << " пройдено, " << failed << " провалено ===\n";
    return failed == 0 ? 0 : 1;
}