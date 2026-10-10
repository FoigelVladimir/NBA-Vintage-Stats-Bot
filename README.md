# NBA Stats Telegram Bot

Исторические данные NBA и BAA в Telegram: игроки, сезоны, сравнения, команды, драфты и архив. Сохранённые сведения читаются из единой SQLite-БД; текущие данные обновляются общей фоновой очередью. Оформление нейтральное. Основной бот поставляется полностью автономно без ИИ-зависимостей и модельного кода; исследовательские наработки изолированы в отдельной лаборатории `ai_lab/`. Live остаётся экспериментальным.

## Состояние на 11 октября 2026

Выполнена безопасная очистка неиспользуемого кода и архитектурное выделение исследовательского модельного пакета в самостоятельный каталог `ai_lab/` по результатам аудита от 10 октября 2026.

Код опубликован в [ветке «Володя»](https://github.com/FoigelVladimir/test/tree/%D0%92%D0%BE%D0%BB%D0%BE%D0%B4%D1%8F), коммит `4e5fd82`.

Основой рабочей `nba_bot/nba_bot_primary.sqlite` является база коллеги **Friend SQL** (10 332 записи, 28 964 сезонных выступления, 80 сезонов). Исходник сохранён в `nba_bot/data/staging/friendsql.sqlite`.

**Текущий статус процесса:** Бот запущен 11.10.2026 в 01:40 (UTC+6): процесс активен, polling `@nba_vintage_stats_bot`, `AsyncDatabaseWriter` (5 000 maxsize) и `LiveDaemon` работают в штатном режиме, входящие события Telegram обрабатываются.

## Архитектура и изоляция AI Lab (`ai_lab/`)

1. **Автономность основного приложения (`nba_bot/`):**
   - Основной бот функционирует без каталога `ai_lab/`, без его зависимостей, импортов, ИИ-кнопок, скрытых обработчиков и упоминаний ИИ в интерфейсе.
   - Из основного приложения полностью удалены исследовательские модули: `StubAIAnalyticsService`, `BaseAIAnalyticsService`, `PercentileRatingService`, `schemas/rating.py`, `schemas/ml_features.py`.
   - Взамен `ml_features.py` создан нейтральный модуль `nba_bot/bot/schemas/metrics.py` с `OfficialMetricsDTO`, содержащий только официальные баскетбольные метрики без исследовательских полей.
   - Из схемы сравнения `HeadToHeadCompareDTO` (`schemas/compare.py`) удалены поле `llm_ai_verdict` и зависимость от `AIAnalyticsPayloadDTO`. Сравнение игроков работает исключительно на базе подтверждённых статистических показателей и формул.
   - Из `loader.py` исключена инициализация `StubAIAnalyticsService`.

2. **Обработка устаревших кнопок Telegram:**
   - Для предотвращения зависания интерфейса при кликах на старые сообщения с кнопками `ai_insight`, `ai_insights`, `ai_seasons`, `ai_season_select` в `nba_bot/bot/handlers/player.py` реализован безопасный fallback: бот отвечает всплывающим уведомлением `Раздел недоступен в этой версии` без перехода на несуществующие экраны и без обращений к сети или лаборатории.

3. **Самостоятельная исследовательская лаборатория (`ai_lab/`):**
   - Выделена в автономный пакет `nba-model-lab` с собственным `pyproject.toml`, не входящим в базовые `requirements.txt` бота.
   - Включает:
     - `src/nba_model_lab/contracts.py`: контракты векторного представления игрока и DTO скоринга;
     - `src/nba_model_lab/features.py`: алгоритмы сборки векторов признаков;
     - `src/nba_model_lab/ratings.py`: детерминированный математический скоринг перцентилей по эпохам;
     - `src/nba_model_lab/services/`: базовый контракт и исследовательский stub-сервис;
     - `src/nba_model_lab/adapters/`: нейтральный адаптер для работы с экспортированными версионированными датасетами;
     - `tests/`: автономные тесты перцентильного скоринга и фич (7 passed).

4. **Гарантия изоляции:**
   - Разработан AST-тест границы изоляции `nba_bot/tests/unit/test_ai_lab_isolation_and_boundary.py`, который статически проверяет все исходные файлы `nba_bot/` на отсутствие любых статических и динамических импортов из `ai_lab`, `nba_model_lab` и удалённых ИИ-модулей.

## Очистка неиспользуемого кода (Dead Code Cleanup)

На основе доказательств аудита проведены адресные точечные удаления без изменения рабочих контрактов и потребителей:
- `bot/analytics/rules/franchise_lineage.py`: удалена функция `parse_season_start_year`, а также пустые неиспользуемые реестры (`MODERN_FRANCHISE_IDENTITIES`, `FRANCHISE_ERA_OVERHAULS`, `FRANCHISE_NAME_TO_TEAM_ID`). Заполненный словарь `TEAM_ID_TO_ABBR` в `adapter.py` сохранён для использующих его форматтеров.
- `bot/analytics/rules/team_ratings_history.py`: удалена неиспользуемая функция `get_season_league_pace_and_ppg` (функция `calculate_historical_team_ratings` сохранена).
- `bot/handlers/compare.py`: удалены дублирующие необработанные хэндлеры `handle_compare_career_mode` и `handle_compare_season_mode`, удалён неиспользуемый алиас `format_comparison_table`.
- `bot/services/nba_api_adapter.py`: удалён неиспользуемый метод `_load_fallback_roster` и лишние импорты `drafthistory`, `DraftPickDTO`, `calculate_team_ratings_ttl`.
- `bot/services/cache_service.py`: удалены неиспользуемые методы `is_revalidating` и `size`.
- `bot/database/repositories/all_star_repository.py`: удалены методы без потребителей `get_roster_by_season`, `bulk_upsert_games`, `bulk_upsert_rosters`.
- `bot/database/repositories/draft_repository.py`: удалены неиспользуемые методы `get_by_year` и `get_by_year_and_round`.
- `bot/database/repositories/playoffs_repository.py`: удалены `get_by_season_and_round` и `get_rounds_by_season`.
- `bot/database/repositories/league_context_repository.py`: удалён неиспользуемый алиас `get_by_season_id`.
- `bot/database/repositories/standings_repository.py`: удалён неиспользуемый алиас `record_game_result`.
- `bot/keyboards/compare.py`: удалён файл-шим, тесты переведены на прямой импорт из `bot/keyboards/player.py`.
- `bot/analytics/rules/data/`: удалён пустой устаревший пакет.
- Очищены неиспользуемые импорты в `main.py`, `config.py`, `loader.py`, репозиториях (`archive_read_repository.py`, `season_roster.py`, `team_ratings_repository.py`), хэндлерах (`archive.py`, `common.py`, `team.py`, `player.py`, `glossary.py`), сервисах (`live_daemon.py`, `operational_monitor.py`, `pilot_metrics.py`, `player_search.py`) и правилах эпох (`era_registry.py`).

## Что доступно пользователю

Все реальные спортивные и баскетбольные разделы полностью сохранены и работают:
- **Поиск игрока**: поиск по 10 332 записям каталога, поддержка транслитерации, русских и английских имён, историческая карточка, карьера и подробная статистика выбранного сезона.
- **Сравнение игроков**: очные сравнения «Head-to-Head» в двух режимах (карьерный итог и сезонный срез) с сохранением сезонных позиций игроков, ориентиров лиги и позиции (`benchmarks`), а также переходом в глоссарий и возвратом к паре.
- **Архив 80 сезонов**: турнирные таблицы (с сохранением исторических дивизионов и групп), сетки плей-офф, награды, сборные всех времён (All-NBA, All-Defensive, All-Rookie), матчи звёзд (All-Star Game) и драфты.
- **Команды и составы**: раздельные экраны команды: текущий состав, игроки сезона, статистика команды и список сезонов.
- **Финансы команд**: рейтинг платежек для потолка («💰 Платежки»), карточка команды («💰 Платежка») и детализация с обоими apron для всех 30 команд. Предупреждения об оценочном характере данных и устаревании сохранены, внешние ссылки и превью отключены.
- **Текущие матчи и Game Log**: предсезонка отделена от регулярного сезона и плей-офф, логи матчей с нормализацией команд `VS`.

## Устройство данных и pipeline

```text
Источник → общая фоновая очередь → проверка ответа → атомарная запись
        → LocalStatsProvider → пользовательский экран
```

Исторические экраны не вызывают сеть. Текущие экраны читают локальные данные и ставят обновление в общую очередь. Базовая схема БД, scheduler, durable-очередь, лимиты запросов (`request_budget.py`), статусы источников и правила публикации сохранены без изменений.

## Установка и запуск

Из корня репозитория:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r nba_bot/requirements.txt
```

Создайте `nba_bot/.env` по `.env.example`: задайте `BOT_TOKEN` и `DATABASE_URL`. Штатная БД — `nba_bot/nba_bot_primary.sqlite`.

Запуск бота:
```powershell
.\.venv\Scripts\python.exe tgbot.py
```

Проверка состояния:
```powershell
.\.venv\Scripts\python.exe nba_bot/scripts/check_runtime_health.py
```

Тестовый инструмент поиска:
```powershell
$env:PYTHONPATH="nba_bot"; .\.venv\Scripts\python.exe nba_bot/test_search.py
```

## Проверки и тесты

1. **Тесты основного бота (`nba_bot`):**
   ```powershell
   $env:PYTHONPATH="nba_bot"; .\.venv\Scripts\python.exe -m pytest nba_bot/tests/unit nba_bot/tests/e2e -q
   ```
   - Тест изоляции ИИ-границы: `test_ai_lab_isolation_and_boundary.py` — **5 passed**.
   - Сравнение игроков и карьера: `test_compare_modes_flow.py`, `test_compare_career_and_season.py`, `test_h2h_accolades_and_team_rings.py` — passed.
   - Карточки игроков и навигация: `test_player_card_flows.py`, `test_navigation_main_menu.py` — passed.
   - Финансы и команды: `test_finance_and_team_history.py` — passed.
   - Архив и эпохи: `test_archive_flows.py`, `test_era_rules.py`, `test_era_safe_stats.py`, `test_all_star_history_clean.py` — passed.
   - Целостность данных: `test_zero_hallucination_integrity.py`, `test_ui_purity_sprint651.py` — passed.

2. **Тесты исследовательской лаборатории (`ai_lab`):**
   ```powershell
   cd ai_lab
   $env:PYTHONPATH="src"; ..\.venv\Scripts\python.exe -m pytest tests -q
   ```
   - Перцентильный скоринг и фичи: `test_percentile_rating.py`, `test_rating_audit.py`, `test_stub_and_features.py` — **7 passed**.

## Ограничения и открытые задачи

- Ручная приёмка экранов Telegram после остановки бота ожидает разрешения конфликта внешнего экземпляра на прежнем устройстве (ошибка 409 Conflict при повторном опросе API).
- Live-транспорт по-прежнему остаётся зависимым от доступности upstream Stats API (ReadTimeout/403 в реальных сетевых условиях).
- В `ai_lab/` исследовательский скоринг перцентилей оформлен как детерминированная математическая модель; обучение нейросетевых весов и реальный ML-инференс являются предметом будущих лабораторных экспериментов.
- Подробный технический контекст, доказательства и протоколы аудита зафиксированы в [ОПИСАНИЕ_ПРОЕКТА.txt](ОПИСАНИЕ_ПРОЕКТА.txt).
