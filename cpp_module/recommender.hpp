// recommender.hpp — ядро алгоритма рекомендаций GameVault
// Только стандартная библиотека C++17, без сторонних зависимостей.
#pragma once

#include <string>
#include <vector>
#include <algorithm>
#include <iterator>
#include <cmath>
#include <cstdlib>
#include <sstream>

namespace gv {

// Веса компонентов итоговой оценки
constexpr double W_GENRE  = 0.6;
constexpr double W_RATING = 0.3;
constexpr double W_YEAR   = 0.1;
constexpr double PICK_W_GENRE  = 0.7;
constexpr double PICK_W_RATING = 0.3;
constexpr int    YEAR_SPAN     = 20;   // горизонт "одной эпохи" в годах
constexpr double MAX_RATING    = 10.0;

struct Game {
    std::string id;
    std::string name;
    std::vector<std::string> genres; // нормализованы: нижний регистр, без дублей, отсортированы
    double rating = 0.0;             // моя оценка 0..10
    int year = 0;                    // 0 = год неизвестен
};

struct Result {
    std::string id;
    double score = 0.0;
};

struct Scored {
    const Game* game;
    double score;
};

// ---------- утилиты ----------

inline std::string trim(const std::string& s) {
    const size_t b = s.find_first_not_of(" \t\r\n");
    if (b == std::string::npos) return "";
    const size_t e = s.find_last_not_of(" \t\r\n");
    return s.substr(b, e - b + 1);
}

// Нижний регистр для латиницы (жанры в каталоге — латиница из RAWG/Steam)
inline std::string lower(std::string s) {
    for (char& c : s) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    return s;
}

inline std::vector<std::string> split(const std::string& s, char delim) {
    std::vector<std::string> out;
    std::string item;
    std::istringstream stream(s);
    while (std::getline(stream, item, delim)) out.push_back(item);
    return out;
}

// " Action , action , RPG " -> {"action", "rpg"}
inline std::vector<std::string> normalizeGenres(const std::string& raw) {
    std::vector<std::string> genres;
    for (const std::string& part : split(raw, ',')) {
        const std::string g = lower(trim(part));
        if (!g.empty()) genres.push_back(g);
    }
    std::sort(genres.begin(), genres.end());
    genres.erase(std::unique(genres.begin(), genres.end()), genres.end());
    return genres;
}

// ---------- компоненты оценки ----------

// Коэффициент Жаккара: |A ∩ B| / |A ∪ B|. Множества обязаны быть отсортированы.
inline double genreSimilarity(const std::vector<std::string>& a,
                              const std::vector<std::string>& b) {
    if (a.empty() || b.empty()) return 0.0;
    std::vector<std::string> common;
    std::set_intersection(a.begin(), a.end(), b.begin(), b.end(),
                          std::back_inserter(common));
    const size_t unionSize = a.size() + b.size() - common.size();
    if (unionSize == 0) return 0.0;
    return static_cast<double>(common.size()) / static_cast<double>(unionSize);
}

inline double ratingCloseness(double a, double b) {
    double d = std::fabs(a - b) / MAX_RATING;
    if (d > 1.0) d = 1.0;
    return 1.0 - d;
}

inline double yearCloseness(int a, int b) {
    if (a <= 0 || b <= 0) return 0.5; // год неизвестен — нейтральное значение
    int d = std::abs(a - b);
    if (d > YEAR_SPAN) d = YEAR_SPAN;
    return 1.0 - static_cast<double>(d) / static_cast<double>(YEAR_SPAN);
}

inline double similarityScore(const Game& a, const Game& b) {
    return W_GENRE  * genreSimilarity(a.genres, b.genres)
         + W_RATING * ratingCloseness(a.rating, b.rating)
         + W_YEAR   * yearCloseness(a.year, b.year);
}

// ---------- отбор ----------

// Единый детерминированный порядок: score ↓, rating ↓, name ↑, id ↑
inline std::vector<Result> topK(std::vector<Scored> scored, size_t k) {
    std::sort(scored.begin(), scored.end(), [](const Scored& a, const Scored& b) {
        if (std::fabs(a.score - b.score) > 1e-9) return a.score > b.score;
        if (std::fabs(a.game->rating - b.game->rating) > 1e-9) return a.game->rating > b.game->rating;
        if (a.game->name != b.game->name) return a.game->name < b.game->name;
        return a.game->id < b.game->id;
    });
    std::vector<Result> out;
    for (size_t i = 0; i < scored.size() && i < k; ++i) {
        out.push_back(Result{scored[i].game->id, scored[i].score});
    }
    return out;
}

inline const Game* findById(const std::vector<Game>& games, const std::string& id) {
    const std::string needle = lower(trim(id));
    for (const Game& g : games) {
        if (lower(g.id) == needle) return &g;
    }
    return nullptr;
}

// Задача А: похожие на указанную игру (сама цель исключается)
inline std::vector<Result> similarGames(const std::vector<Game>& games,
                                        const std::string& targetId, size_t k) {
    const Game* target = findById(games, targetId);
    if (target == nullptr || k == 0) return {};
    std::vector<Scored> scored;
    scored.reserve(games.size());
    for (const Game& g : games) {
        if (g.id == target->id) continue;
        scored.push_back(Scored{&g, similarityScore(*target, g)});
    }
    return topK(std::move(scored), k);
}

// Задача Б: подбор по предпочтительным жанрам и минимальной оценке.
// Пустой список жанров = "любой жанр", тогда сортировка чисто по оценке.
inline std::vector<Result> pickGames(const std::vector<Game>& games,
                                     const std::vector<std::string>& preferred,
                                     double minRating, size_t k) {
    if (k == 0) return {};
    const bool anyGenre = preferred.empty();
    std::vector<Scored> scored;
    scored.reserve(games.size());
    for (const Game& g : games) {
        if (g.rating < minRating - 1e-9) continue;
        double genreMatch = 1.0;
        if (!anyGenre) {
            std::vector<std::string> common;
            std::set_intersection(preferred.begin(), preferred.end(),
                                  g.genres.begin(), g.genres.end(),
                                  std::back_inserter(common));
            if (common.empty()) continue; // ни одного совпавшего жанра — не рекомендуем
            genreMatch = static_cast<double>(common.size())
                       / static_cast<double>(preferred.size());
        }
        const double score = PICK_W_GENRE * genreMatch
                           + PICK_W_RATING * (g.rating / MAX_RATING);
        scored.push_back(Scored{&g, score});
    }
    return topK(std::move(scored), k);
}

} // namespace gv