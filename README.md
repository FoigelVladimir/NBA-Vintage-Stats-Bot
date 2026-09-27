# 🏀 NBA Stats Telegram Bot

Асинхронный высокопроизводительный Telegram-бот на базе **Python 3.13** и **aiogram 3.x**, предоставляющий мгновенный доступ к актуальной и исторической статистике Национальной Баскетбольной Ассоциации (NBA).

Архитектура спроектирована по стандартам **Clean Architecture**, **SOLID**, **DRY**, **KISS** и **PEP 8** с максимальной степенью типизации (Pydantic v2 frozen DTO, строгие аннотации типов без `Any`, Google Style Docstrings) и 100% тестовым покрытием (155 тестов).

---

## 🛠 Технологический стек

* **Язык и рантайм:** Python 3.13 / 3.11+
* **Telegram-фреймворк:** `aiogram >= 3.4.0` (Router, Filters, Middlewares, FSM, Typed CallbackData)
* **База данных и ORM:** SQLite, `SQLAlchemy >= 2.0` (асинхронный движок), `aiosqlite`, `greenlet`
* **Схемы и валидация:** `Pydantic >= 2.0` (`ConfigDict(frozen=True)` для всех DTO), `pydantic-settings`
* **Внешняя статистика:** `nba_api` (`CommonPlayerInfo`, `PlayerCareerStats`, `PlayerGameLog`, `CommonTeamRoster`, `LeagueStandingsV3`, `TeamEstimatedMetrics`)
* **Поисковый движок:** `rapidfuzz` (WRatio, токенизация, нормализация европейской диакритики)
* **Аналитический контур:** `bot/analytics/` и `bot/services/` (`OfficialAnalyticsService`, чистые отраслевые формулы NBA, Feature Store под ML/LLM)
* **Тестирование:** `pytest >= 8.0`, `pytest-asyncio >= 0.23` (155 тестов: Unit, Integration, E2E, 100% pass)

---

## ✨ Ключевые возможности

* **Мгновенный локальный поиск игроков (<150 мс):** Полнотекстовый нечеткий поиск по реестру из 5 103 игроков ассоциации с поддержкой русской транслитерации и очисткой диакритики без внешних API-запросов.
* **Интерактивная 5-экранная карточка игрока:** Текущий сезон, карьера, история сезонов с пагинацией, логи матчей (Regular/Playoffs) и расширенная аналитика.
* **Хаб «Команды» (Teams Hub):** Составы клубов, аналитика (Pace, ORTG, DRTG, Net Rating), турнирные таблицы конференций и сквозная навигация (Cross-Linking) между ростером и карточками игроков с сохранением контекста возврата.
* **Хаб «Архив и история» (1946–2024):** Полный исторический архив за 78 сезонов NBA, навигация по 8 декадам, карточки финалов, сборные All-NBA и Матчи Всех Звезд.
* **Head-to-Head сравнение игроков:** Интерактивное сопоставление двух баскетболистов по официальным метрикам с динамическим индикатором преимущества `🟢` и моноширинной сеткой.
* **Мобильная верстка Adaptive Monospace Grid:** Жесткий лимит ширины строк таблиц (до 28–30 символов), полностью устраняющий горизонтальные переносы строк и искажения на экранах iOS и Android.
* **Строгое разделение слоев данных:** 100% соответствие официальным формулам NBA (Game Score, TS%, eFG%, AST/TOV) и изолированная точка расширения под интеграцию ML/LLM моделей (AI Lab).

---

## 🚀 Хронология разработки (Спринты 1–5)

### Спринт 1: Фундамент данных и нечеткий поиск
* Реализован слой доступа к данным через паттерн **Repository** (`BaseRepository[ModelType]`, `PlayerRepository`, `TeamRepository`).
* Развернута база данных SQLite (`nba_bot.db`, ~352 КБ) с сидингом реестра из 5 103 игроков и 30 клубов NBA с 1946 года.
* Спроектирован многоуровневый алгоритм поиска `player_search.py`: фонетическая транслитерация (*«Леброн»* $\to$ *«lebron»*), удаление диакритики (*Dončić* $\to$ *Doncic*) и ранжирование через `rapidfuzz` (<120–150 мс).
* Базовое покрытие тестами: 50 тестов.

### Спринт 2: Интеграция API, кэширование и карточка игрока
* Реализован адаптер `NBAApiAdapter` над библиотекой `nba_api` с инверсией зависимостей через ABC-контракт `BaseStatsProvider`.
* Блокирующий ввод-вывод библиотеки изолирован с помощью `asyncio.to_thread`.
* Выстроена система сетевой устойчивости: семафор очереди `asyncio.Semaphore(1)` с паузой от 1.0–1.5 с, Exponential Backoff с Jitter (до 3 попыток) и мягкая деградация `StatsServiceUnavailableError`.
* Внедрен двухуровневый `CacheService`: динамический TTL (12 часов) для текущих игр и перманентный кэш (`ttl=None`) для завершенных сезонов и биографий (<1 мс).
* Спроектирована интерактивная карточка игрока с 5 экранами: Текущий сезон, Карьера, Сезоны с пагинацией (>8 сезонов), Game Log и Advanced Stats.

### Спринт 3: Хаб «Команды» (Teams Hub) и Cross-Linking
* Контракт провайдера расширен методами получения ростеров (`get_team_roster`), турнирных таблиц (`get_standings` через `LeagueStandingsV3`) и командных рейтингов (`get_team_stats` через `TeamEstimatedMetrics`).
* Реализована сквозная навигация (Cross-Linking Entities): переход из ростера в карточку игрока с динамической трансформацией кнопки «Назад» в `[ ⬅️ В ростер команды ]` без потери контекста.
* Настроено дифференцированное кэширование: ростеры и статистика клубов — 12 часов, таблица Standings — 2 часа.
* Набор тестов расширен до 89.

### Спринт 4: Хаб «Архив и история» (1946–2024) и Feature Store
* Создана ORM-модель `SeasonArchive` и предзагружена база данных из 78 исторических сезонов ассоциации по 8 декадам с временем отклика карточек <1 мс.
* Добавлены исторические срезы сборных All-NBA (1-я, 2-я и 3-я сборные) и Матчей Всех Звезд с поддержкой сквозных переходов в карточки легенд лиги.
* Сформирован каркас Feature Store (`bot/analytics/`) и витрина признаков `PlayerFeatureVectorDTO` для подготовки датасета под обучение нейросетей.
* Набор тестов расширен до 110.

### Спринт 5: UI/UX Grid, официальные формулы, Head-to-Head и сетевой патч
* **Adaptive Monospace Grid:** Внедрен модуль `bot/presentation/grid_formatter.py` со строгим лимитом ширины строк моноширинных таблиц $\le 28–30$ знаков. Турнирная таблица откалибрована ровно в 28 символов (` # KOM   W-L  WIN%   GB STRK`), процент побед переведен в формат `73.2%`, а серии `STRK` нормализованы без внутренних пробелов.
* **Сегментация Regular Season / Playoffs:** Добавлена контекстная маркировка игровых логов (`🏀 РЕГ`, `🏆 ПО`), инлайн-переключатель срезов и изолированное кэширование по ключам `stats:{id}:gamelog:regular` и `stats:{id}:gamelog:playoffs`.
* **Патч `KeyError: 'resultSet'`:** В адаптер встроен метод `safe_extract_result_set` для унифицированной обработки ответов со словарями `"resultSet"` и массивами `"resultSets"`, добавлены стабильные заголовки `NBA_HEADERS` и таймаут 10 с.
* **Официальные стандарты NBA:** Удалены эвристические коэффициенты и искусственная шкала 0–100 в пользу стандартных отраслевых формул:
  * **Hollinger Game Score (GmSc):**
    $$PTS + 0.4 \times FGM - 0.7 \times FGA - 0.4 \times (FTA - FTM) + 0.7 \times OREB + 0.3 \times DREB + STL + 0.7 \times AST + 0.7 \times BLK - 0.4 \times PF - TOV$$
  * **True Shooting Percentage (TS%):**
    $$\frac{PTS}{2 \times (FGA + 0.44 \times FTA)}$$
  * **Effective Field Goal Percentage (eFG%):**
    $$\frac{FGM + 0.5 \times FG3M}{FGA}$$
  * **Assist-to-Turnover Ratio (AST/TOV):** $\frac{AST}{TOV}$ с валидацией деления на ноль.
  * **3P Attempt Rate (3PAr)**, **Free Throw Attempt Rate (FTr)** и **Stocks** ($STL + BLK$).
* **Изоляция AI Lab:** Выделен `OfficialAnalyticsService` для детерминированных спортивных расчетов и заглушка `StubAIAnalyticsService` под инференс собственной LLM.
* **Head-to-Head сравнение:** FSM-сценарий выбора второго игрока через нечеткий поиск, параллельный сбор данных (`asyncio.gather`), моноширинная верстка (30 символов) и динамический индикатор `🟢` (с инверсией для показателя потерь TOV).
* **Тестовое покрытие:** Общее число автоматизированных проверок доведено до **155 (100% pass)**.

---

## 📂 Структура проекта

```text
nba_bot/
├── bot/
│   ├── analytics/               # Интеллектуальный слой и Feature Store
│   │   ├── __init__.py          # Экспорт официальных метрик
│   │   └── feature_extractor.py # Официальные формулы лиги (Game Score, TS%, eFG%, AST/TOV)
│   ├── presentation/            # Адаптивная моноширинная дизайн-система
│   │   ├── __init__.py          # Экспорт компонентов верстки
│   │   └── grid_formatter.py    # Сетка <= 30 знаков, pad_cell, render_table, format_standings_table
│   ├── database/                # Слой базы данных SQLite / SQLAlchemy
│   │   ├── repositories/        # Репозитории (base.py, player.py, team.py, archive.py)
│   │   ├── base.py              # DeclarativeBase SQLAlchemy
│   │   ├── models.py            # ORM-модели (Player, Team, SeasonArchive)
│   │   ├── session.py           # AsyncEngine, sessionmaker
│   │   ├── seed_archive_data.py # 78 исторических сезонов NBA (1946–2024)
│   │   └── seed_all_nba_data.py # Исторические составы сборных All-NBA и All-Star
│   ├── handlers/                # Обработчики событий aiogram 3
│   │   ├── common.py            # /start, /help, навигация, поиск игроков
│   │   ├── player.py            # Карточка игрока (5 веток), официальный Advanced-профиль
│   │   ├── team.py              # Хаб «Команды», ростеры, таблица Standings, статистика
│   │   ├── archive.py           # Хаб «Архив сезонов», декады, сезоны, All-NBA, All-Star
│   │   └── compare.py           # Модуль сравнения двух игроков Head-to-Head
│   ├── keyboards/               # Инлайн и Reply клавиатуры
│   │   ├── common.py            # Главное меню (ReplyKeyboard)
│   │   ├── player.py            # Карточка игрока, пагинатор сезонов, динамический back_to
│   │   ├── team.py              # Хаб команд, сетка 15 команд, ростер, таблица
│   │   ├── archive.py           # Сетка декад, сетка сезонов 3 в ряд, All-NBA, All-Star
│   │   └── compare.py           # Клавиатуры отмены и выбора кандидата сравнения
│   ├── middlewares/             # Внедрение зависимостей сессии БД
│   ├── schemas/                 # Строгие Pydantic v2 frozen DTO
│   │   ├── player.py            # Схемы игрока и результатов поиска
│   │   ├── team.py              # Схемы команд: Roster, Standings, AdvancedStats
│   │   ├── stats.py             # DTO статистики (season_type, game_badge)
│   │   ├── archive.py           # DTO архива: SeasonArchiveDTO, AllNBATeamDTO, AllStarGameSummaryDTO
│   │   ├── ml_features.py       # DTO метрик: OfficialMetricsDTO, PlayerFeatureVectorDTO, AIAnalyticsPayloadDTO
│   │   └── compare.py           # DTO сравнения: PlayerCompareItemDTO, HeadToHeadCompareDTO
│   ├── services/                # Бизнес-логика сервисов
│   │   ├── base_stats_provider.py        # ABC-контракт провайдера статистики (+All-NBA, +All-Star)
│   │   ├── nba_api_adapter.py            # Адаптер nba_api с safe_extract_result_set и NBA_HEADERS
│   │   ├── cache_service.py              # Двухуровневый кэш (TTL 2-12ч + Permanent ttl=None)
│   │   ├── player_search.py              # Сервис нечеткого поиска игроков
│   │   ├── base_ai_analytics.py          # ABC-контракт аналитического сервиса
│   │   ├── official_analytics_service.py # Официальный аналитический расчет
│   │   └── stub_ai_analytics_service.py  # Изолированная заглушка под LLM
│   ├── utils/                   # Утилиты транслитерации и нормализации
│   ├── config.py                # Настройки бота (Pydantic Settings)
│   └── loader.py                # Экземпляры Bot, Dispatcher и Dependency Injection
├── scripts/
│   └── seed_database.py         # Сидинг игроков, команд и исторических сезонов
├── tests/                       # 155 тестов (Unit, Integration, E2E, 100% pass)
│   ├── conftest.py              # Фикстуры SQLite in-memory, MockStatsProvider
│   ├── unit/                    # Модульные тесты (транслитерация, поиск, формулы, DTO, сетки)
│   ├── integration/             # Интеграционные тесты (репозитории, кэш, команды, архив, сборка DTO)
│   └── e2e/                     # Сквозные сценарии взаимодействия с ботом
├── nba_bot.db                   # Локальная база SQLite (5 103 игрока, 30 клубов)
├── pytest.ini                   # Конфигурация запуска тестов
├── requirements.txt             # Зависимости проекта
├── test_search.py               # Скрипт проверки нечеткого поиска
├── tgbot.py                     # Стартовый скрипт-шорткат
└── main.py                      # Главная точка входа приложения
## 🧪 Пирамида автоматизированного тестирования

Проект покрыт **155 тестами** (100% успешный прогон):

### Unit-тесты (89 тестов)
* Транслитерация, фонетика и очистка европейской диакритики.
* Ранжирование и граничные условия нечеткого поиска игроков.
* Точность математических формул Hollinger Game Score на эталонных матчах Майкла Джордана (64.6) и Кобе Брайанта (63.5).
* Формулы TS%, eFG%, AST/TOV, 3PAr, FTr с защитой от деления на ноль.
* Геометрия строк `grid_formatter`: строгий лимит $\le 28$ знаков для Standings и $\le 30$ знаков для Head-to-Head.
* Обработка гетерогенных ответов `nba_api` (`resultSet` vs `resultSets`).
* Иммутабельность Pydantic v2 DTO (`frozen=True`).

### Integration-тесты (21 тест)
* Асинхронные CRUD-операции репозиториев игроков, команд и архива.
* Двухуровневый кэш, валидация TTL (12ч / 2ч / перманентно) и замеры производительности (<1 мс).
* Изолированное кэширование Game Log по раздельным турнирным ключам.
* Сборка DTO сравнения игроков с параллельной загрузкой данных.

### End-to-End тесты (45 тестов)
* Диалоговые сценарии команд `/start`, `/help`, текстового поиска игроков и навигации.
* Полный цикл переходов внутри 5 экранов карточки игрока.
* Хаб команд: ростеры, таблицы, переходы в карточки игроков и контекстный возврат.
* Исторический хаб: эпохи, сезоны, All-NBA, All-Star и сквозная навигация.
* Полный FSM-сценарий сравнения игроков Head-to-Head (включая отмену и защиту от сравнения игрока с самим собой).

---

## ⚙️ Установка и запуск

### 1. Клонирование репозитория и настройка окружения

```bash
git clone [https://github.com/your-username/nba-stats-bot.git](https://github.com/your-username/nba-stats-bot.git)
cd nba-stats-bot

python -m venv .venv

# Для Windows:
.venv\Scripts\activate

# Для Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt

### 2. Конфигурация (.env)

Создайте файл `.env` в корневой директории:

```env
BOT_TOKEN=your_telegram_bot_token_here
DATABASE_URL=sqlite+aiosqlite:///nba_bot/nba_bot.db
CACHE_TTL_HOURS=12
DEBUG=False

### 3. Сидинг базы данных

Инициализируйте локальную базу данных историческими данными:

```bash
python nba_bot/scripts/seed_database.py

### 4. Запуск тестов

```bash
pytest nba_bot

### 5. Запуск бота

```bash
python tgbot.py
