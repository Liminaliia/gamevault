// recommender.cpp — консольная обёртка: читает каталог из stdin, пишет рекомендации в stdout.
// Сборка: g++ -std=c++17 -O2 -Wall -Wextra -static -o gamevault.exe recommender.cpp
#include "recommender.hpp"
#include <iostream>
#include <iomanip>

#ifdef _WIN32
#include <windows.h>
#endif

int main() {
    #ifdef _WIN32
    SetConsoleOutputCP(65001); // говорим консоли: вывод будет в UTF-8
#endif
    std::ios::sync_with_stdio(false);

    // Строка 1: режим|параметр|сколько|мин_оценка
    std::string header;
    if (!std::getline(std::cin, header)) {
        std::cerr << "Ошибка: пустой ввод\n";
        return 1;
    }
    const std::vector<std::string> h = gv::split(gv::trim(header), '|');
    if (h.size() < 4) {
        std::cerr << "Ошибка: ожидался заголовок режим|параметр|k|мин_оценка\n";
        return 1;
    }
    const std::string mode  = gv::lower(gv::trim(h[0]));
    const std::string param = gv::trim(h[1]);

    size_t k = 0;
    double minRating = 0.0;
    try {
        k = static_cast<size_t>(std::stoul(gv::trim(h[2])));
        minRating = std::stod(gv::trim(h[3]));
    } catch (...) {
        std::cerr << "Ошибка: некорректные числовые параметры\n";
        return 1;
    }

    // Строка 2: количество игр
    std::string countLine;
    if (!std::getline(std::cin, countLine)) {
        std::cerr << "Ошибка: не указано количество игр\n";
        return 1;
    }
    size_t n = 0;
    try {
        n = static_cast<size_t>(std::stoul(gv::trim(countLine)));
    } catch (...) {
        std::cerr << "Ошибка: некорректное количество игр\n";
        return 1;
    }

    // Далее n строк: id|название|жанры|оценка|год
    std::vector<gv::Game> games;
    games.reserve(n);
    for (size_t i = 0; i < n; ++i) {
        std::string line;
        if (!std::getline(std::cin, line)) break;
        const std::vector<std::string> f = gv::split(line, '|');
        if (f.size() < 5) continue; // битая строка — пропускаем, не падаем
        gv::Game g;
        g.id     = gv::trim(f[0]);
        g.name   = gv::trim(f[1]);
        g.genres = gv::normalizeGenres(f[2]);
        try { g.rating = std::stod(gv::trim(f[3])); } catch (...) { g.rating = 0.0; }
        try { g.year   = std::stoi(gv::trim(f[4])); } catch (...) { g.year = 0; }
        if (g.id.empty()) continue;
        games.push_back(std::move(g));
    }

    std::vector<gv::Result> results;
    if (mode == "similar") {
        if (gv::findById(games, param) == nullptr) {
            std::cerr << "Ошибка: игра с id '" << param << "' не найдена\n";
            return 3;
        }
        results = gv::similarGames(games, param, k);
    } else if (mode == "pick") {
        const std::vector<std::string> preferred =
            (param.empty() || param == "*") ? std::vector<std::string>{}
                                            : gv::normalizeGenres(param);
        results = gv::pickGames(games, preferred, minRating, k);
    } else {
        std::cerr << "Ошибка: неизвестный режим '" << mode << "' (ожидается similar или pick)\n";
        return 2;
    }

    std::cout << results.size() << "\n";
    std::cout << std::fixed << std::setprecision(4);
    for (const gv::Result& r : results) {
        std::cout << r.id << "|" << r.score << "\n";
    }
    return 0;
}