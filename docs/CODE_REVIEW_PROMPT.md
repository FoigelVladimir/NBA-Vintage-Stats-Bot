# Промпт для Codex: очистка NBA-бота и выделение модельного проекта

Дата аудита: 10 октября 2026. Рабочий каталог: `I:\Пет проект\test`.
Ветка: `Kallaborators`. Проверенный исходный коммит: `398ba60508140383d93422a6b43431b946b4a50e`.
Аудит обновлён после импорта `origin/Володя` на `398ba60`. Ранее проверялось состояние `58cf834` / `00bb14c`; старый реестр заменён новым, выводы повторно проверены.

Этот документ — результат аудита и задание на последующую реализацию. Очистка исходников и перенос модулей пока не выполнены. Не считай перечисленных кандидатов уже удалёнными. Пользователь отдельно запросил этот файл; это исключение из правила AGENTS.md о двух пользовательских документах.

## Задание

Ты продолжаешь разработку исторического NBA Telegram-бота. Проведи безопасную очистку неиспользуемого кода по доказательствам ниже и выдели модельные наработки в самостоятельную папку `ai_lab/`. Основной поставляемый бот должен работать без этого каталога, его импортов, ИИ-кнопок, скрытых ИИ-обработчиков и текстов об ИИ-аналитике. Обычные баскетбольные формулы, архивы, сравнение игроков, Advanced Stats, турнирные таблицы и глоссарий должны сохраниться.

Коллега параллельно исправляет live-информацию. Не переписывай live-транспорт, scheduler, очередь, правила публикации и SQL-схему под видом удаления мёртвого кода. До начала реализации заново проверь HEAD и изменения коллеги: выводы этого документа привязаны к указанной версии.

## Охват и метод

Проверен каждый из 407 отслеживаемых файлов исходного дерева: 360 Python-файлов и 47 остальных файлов. Все Python-файлы разобраны AST без исполнения их модулей. Проанализированы импорты, относительные импорты, импорты внутри функций, инициализаторы пакетов, определения функций/классов, упоминания имён, точки входа и динамическая маршрутизация. Всего найдено 2576 определений функций/классов, включая тесты и вложенные определения.

Машинное доказательство: `docs/code-review-inventory.json`. Для каждого файла сохранены SHA256, размер, категория, импортирующие файлы и определения с номерами строк. SHA256 двух основных документов относятся к состоянию до добавления результата аудита.

Категории исходного прохода:

| Категория | Файлов | Значение |
|---|---:|---|
| runtime-import-reachable | 139 | Консервативно достижимы по импортам от `tgbot.py` / `nba_bot/main.py` |
| test-only-import | 2 | Импортируются тестами, не найдены в графе запуска |
| no-static-import | 1 | Не найден статический импорт |
| tool | 56 | Скрипты и инициализаторы каталогов инструментов |
| test | 162 | Тестовые исходники, fixtures, conftest и ручной `test_search.py` |
| non-python-resource | 47 | Документация, настройки, deployment, manifests и исходные данные |

Достижимость по импорту не означает вызов функции: `__init__.py` импортирует многие сервисы заранее. Отсутствие обычного вызова не доказывает мёртвый код: aiogram-декораторы, ORM metadata, Pydantic validators, pytest fixtures, Protocol/ABC-контракты, CLI и `getattr(transport, operation)` имеют другие механизмы использования. AST-проход охватывает каждый файл; ручной разбор углублён в кандидатов, точки регистрации и границы ИИ. Он не является доказательством прохождения всех путей выполнения каждой функции.

Локальные `.env`, рабочая БД, backups, логи, `.venv`, игнорируемый staging и внешние пользователи API не входят в список отслеживаемых исходников. Их нельзя объявлять мусором. Проверка не включала изменение БД, запуск импортёров, сетевые запросы, ручную приёмку Telegram или полный тестовый прогон.

## Главные выводы

1. В этой версии почти нет целых Python-модулей, которые можно безусловно удалить только по отсутствию импортов. Основная очистка — на уровне лишних функций, импортов, совместимых aliases и смешанных обязанностей.
2. ИИ не отключён архитектурно. `loader.py` создаёт `StubAIAnalyticsService`, пакеты экспортируют ИИ-классы, `player.py` принимает старые ИИ-callbacks. Отсутствие кнопки в карточке не изолирует модуль.
3. Названия `analytics`, `FeatureExtractor`, `OfficialAnalyticsService` и `ml_features` скрывают смесь обычной статистики и исследовательских функций. Перенос этих файлов целиком сломает реальные экраны.
4. Детерминированный рейтинг перцентилей — математический скоринг, не подтверждённый inference обученной модели. В `StubAIAnalyticsService.get_ai_insight` возвращается `is_ai_available=True`, хотя текст сообщает о будущем обучении. Реальную обученную модель этот код не демонстрирует.
5. Старые служебные скрипты встречаются с путями прежней БД. Это отдельный технический долг; не удаляй инструменты построения архивов только потому, что бот их не импортирует.

## Обновление аудита по новой версии коллеги

После `00bb14c` в upstream появились общие live/day pipelines (включая прежний `5984897`), затем `38ef4d1` и `398ba60`. Последний коммит сверяет бесплатные финансовые источники для 30 команд и фиксирует границы публикации. Это обновление кода, не перенос рабочей БД коллеги и не запуск новой версии бота на этом компьютере.

Повторно разобраны новые источники, регистрация, схемы и потребители. Первоначальный набор кандидатов A в основном сохранился; ссылки на изменившиеся строки player/adapter актуализированы. `OfficialAnalyticsService` теперь также передаёт `benchmarks` и `season_position`; эти поля и сезонные позиции надо сохранить при выделении сравнения.

Новые используемые компоненты, которые нельзя удалять как research/dead code:

- `analytics/season_context.py`: реальные средние показатели лиги/позиции и подписи метрик. Вызывается LocalStatsProvider и форматированием player-экранов; это обычная статистика, а не модельный inference.
- `services/stats_live.py`: проверка HTTP перед JSON, Stats session/client и parsing. Подключён adapter; не удалять как альтернативный неиспользуемый transport.
- `services/coverage_schedule.py`: DailyCoverageScheduler и полный registry операций. Вызывается durable scheduler. Строковые operation names в registry/RESULT_TYPES — потребители, даже если нет обычного вызова функции.
- `services/request_budget.py`: приоритетный допуск и лимит сетевых попыток; подключён worker и adapter.
- `active_advanced_batch.py`, `active_career_source.py`, `active_player_batch.py`, `league_leaders.py`, `player_status_sync.py`: общие источники и статусное покрытие, подключённые к очереди через source_handlers.
- `player_game_batch.py`, `player_batch_validation.py`, `recent_player_games.py`, `player_stats_sync.py`, `postgame_refresh.py`, repository `player_game_logs.py`: восстановлены реальные общие обновления и локальные Game Log/ledger; их отсутствие в старом снимке больше не актуально.
- `services/finance.py`, `schemas/finance.py`: проверяемый JSON-ledger, локальные финансовые экраны и source publishing. Provider, scheduler и player/team handlers содержат потребителей. Ledger приходит из явно настроенного import-файла, не из произвольного evidence JSON. Не объявлять source reconciliation полной опубликованной зарплатной ведомостью.
- `services/team_history.py`: история названий/переездов и исчезнувшие команды; зарегистрированы callback-пути в team handlers.
- Новые classify/review/status-evidence/identity/revalidation/friend-corrections CLI — инструменты исправления и проверки каталога; не запускать их против production во время статического cleanup.

Условия приёмки AI extraction расширяются: сохранить сезонные benchmarks, сезонную позицию игрока, финансовые return callbacks, историю команд, новое фоновое покрытие, budgets и состояние очереди. Исследовательский `ai_lab` не должен становиться обязательным источником этих функций.

Старые UI-фиксы не считать выполненными импортом: центральный `screen_data_status.py` всё ещё добавляет предупреждения/очередь и теперь сообщения об HTTP/timeout; `finance.source_note` имеет собственное предупреждение об устаревании. Это отдельные пользовательские решения, не мёртвый код. Группировку эпох пользователь отменил менять. Возврат Game Log/day pipeline не доказывает доступность API в реальном матче.

## A. Кандидаты на точечное удаление

Здесь «нет потребителей» означает отсутствие найденных вызовов/ссылок во всём проверенном репозитории, а не гарантию отсутствия внешнего клиента. Перед удалением повтори поиск по свежей версии и проверь aliases/строковые имена. Номера строк относятся к исходному коммиту.

| Файл и символ | Доказательство и предлагаемое действие |
|---|---|
| `bot/analytics/rules/franchise_lineage.py:21`, `parse_season_start_year` | Найдено только определение. Удалить, если новая версия не ввела потребителей. Не удалять `FranchiseLineageRegistry`: он используется архивом, карточками и форматтерами. |
| `bot/analytics/rules/team_ratings_history.py:5`, `get_season_league_pace_and_ppg` | Найдено только определение. Удалить отдельно. `calculate_historical_team_ratings` сохранить. |
| `bot/handlers/compare.py:283`, `handle_compare_career_mode`; `:292`, `handle_compare_season_mode` | Не декорированы, вызовов нет. Зарегистрированный `handle_compare_mode_choice` уже обрабатывает режимы. Удалить дублирующие wrappers после E2E обоих режимов. |
| `bot/handlers/compare.py:130`, `set_player_repository` | Сам setter не вызывается. Однако `_player_repo` читается в поиске второго игрока. Не удалять всё DI-поведение автоматически: либо сохранить setter как осознанный контракт, либо удалить setter и запасной global одновременно, сохранив параметр репозитория и реальный путь поиска. |
| `bot/handlers/player.py:667`, `format_ai_insight` | Вызовов нет; действующая ветка использует `format_ai_analytics_screen` напрямую. Внутри создаются условные сезоны `2024-25` / `1995-96`. Удалить из основного бота; в лабораторию переносить только при наличии конкретной необходимости. |
| `bot/services/nba_api_adapter.py:2644`, `_load_fallback_roster` | Вызовов нет. Метод превращает состав клуба в DNP-протокол с нулевыми показателями и определяет стартеров по первым пяти строкам. Удалить метод, не заменяя им отсутствующий Box Score. Другие методы adapter не затрагивать. |
| `bot/services/cache_service.py:112`, `is_revalidating`; `:150`, `size` | Потребителей не найдено. Низкий приоритет: удалить только после проверки служебного/внешнего API. Сам CacheService, SWR, TTL и invalidation используются. |
| `bot/database/repositories/all_star_repository.py:26`, `get_roster_by_season`; `:36`, `bulk_upsert_games`; `:56`, `bulk_upsert_rosters` | Поиск не нашёл вызовов этих методов. Это кандидаты на сокращение старого API, а не разрешение удалить архив All-Star или SQL-таблицы. Другие методы/тестовые контрактные сценарии разобрать отдельно. |
| `bot/database/repositories/draft_repository.py:34`, `get_by_year`; `:51`, `get_by_year_and_round` | Вызовов не найдено; импортёр использует другой API. Удалить эти методы только после проверки всех 56 инструментальных файлов. `bulk_upsert`, потребители импорта и таблица драфтов остаются. |
| `bot/database/repositories/playoffs_repository.py:27`, `get_by_season_and_round`; `:40`, `get_rounds_by_season` | Вызовов не найдено. Проверить импортёр и прямые SQL-чтения, удалить только методы, не весь исторический pipeline. |
| `bot/database/repositories/league_context_repository.py:94`, `get_by_season_id` | Неиспользуемый alias для `get_by_season`. Сократить alias, если внешней совместимости не требуется. Контексты лиги, prewarm и era-aware формулы сохранять до отдельной проверки потребителей. |
| `bot/database/repositories/standings_repository.py:126`, `record_game_result` | Неиспользуемый alias для `update_standings_from_game`. Удалить alias; сам regular-only guard и используемый метод не ослаблять. |
| `bot/services/base_ai_analytics.py:46`, `extract_features` | Вызовов alias не найдено. Из основного runtime вывести весь ИИ-контракт; в лаборатории выбрать один API вместо двойного имени. |
| `bot/services/official_analytics_service.py:56`, `calculate_official_metrics` | Вызовов метода не найдено. Его имя не означает, что весь сервис не используется: `build_compare_payload` и `get_player_career_accolades` используются в экранах. Удалять/переносить метод отдельно. |

Дополнительные кандидаты уровня файлов:

- `nba_bot/bot/analytics/rules/data/__init__.py`: только строка документации, статических потребителей нет. Возможна очистка пустого пакета после проверки внешних путей и будущих данных; выгода невелика.
- `nba_bot/bot/keyboards/compare.py`: слой re-export функций из `keyboards/player.py`, не самостоятельная реализация. Runtime импортирует напрямую `player.py`; shim нужен тестам. Сначала заменить тестовые импорты и проверить внешнюю совместимость; затем удалить shim.
- `nba_bot/bot/database/repositories/champion_roster_repository.py`: найдено использование в `tests/unit/test_player_career_accolades.py`, но не в runtime/tools. Реальные карьерные титулы читаются другим путём. Кандидат на legacy-слой; наличие теста не доказывает использование приложением. До удаления подтвердить, что тест не защищает нужный importer API. Модель `HistoricalChampionRoster` и существующая таблица не удаляются этим решением.
- `nba_bot/scripts/seed_database.py`: бывший seeder намеренно заменён отказом с инструкцией построить primary. Это предохранитель, а не забытая реализация. Сохранить явный отказ либо удалить сам CLI с обновлением всех команд; не восстанавливать статический seed.
- `nba_bot/test_search.py`: ручной smoke-инструмент поиска с `__main__`, поэтому не мёртвый модуль. Можно перенести в каталог инструментов и уточнить назначение; не требовать обычного импорта.

## B. Неиспользуемые импорты и compatibility-остатки

Ниже — адресные кандидаты, проверенные поиском в соответствующих файлах. Для `__init__.py` и wrapper-модулей AST-неиспользование само по себе не основание для удаления: имя может быть публичным экспортом.

- `nba_bot/main.py`: `ArchiveRepository`.
- `bot/config.py`: `os`.
- `bot/loader.py`: `LeagueContextRepository`.
- `bot/database/archive_read_repository.py`: `quote`.
- `bot/database/repositories/season_roster.py`: `and_`, `or_`, `true`.
- `bot/database/repositories/league_context_repository.py`: `EraRuleFlag`, `EraRegistry`.
- `bot/database/repositories/team_ratings_repository.py`: импорт `TeamRatingRecord` — отдельно от модели и таблицы.
- `bot/handlers/archive.py`: `get_main_keyboard`, `format_weight`, `AllDefensiveTeamDTO`, `AllRookieTeamDTO`, `AllStarGameFormat`, `AllStarGameSummaryDTO`.
- `bot/handlers/common.py`: `get_main_keyboard`, `PlayerDetail`.
- `bot/handlers/compare.py`: `format_comparison_table`; это alias, реальный formatter `format_head_to_head_screen` оставить.
- `bot/handlers/glossary.py`: `html`, `Optional`, `get_all_explanations`.
- `bot/handlers/player.py`: `TelegramBadRequest`, `get_player_rating_kb`, `RATING_METRICS_TOOLTIPS`, `format_player_rating_card`, `render_bar`.
- `bot/handlers/team.py`: `TelegramBadRequest`, `build_team_logo_url`, `format_team_ratings_preseason_stub`, `get_main_keyboard`, `TeamRosterDTO`, `is_current`.
- `bot/keyboards/archive.py`: `SeasonArchiveDTO`; `common.py`: `InlineKeyboardButton`; `glossary.py`: `Optional`.
- `bot/presentation/media_preview.py`: `Optional`; `bot/schemas/league_context.py`: `Union`.
- `bot/services/live_daemon.py`: `GameStatus`; `operational_monitor.py`: `Path`; `pilot_metrics.py`: `asyncio`, `logging`; `player_search.py`: `Player`.
- `bot/services/nba_api_adapter.py`: `drafthistory`, `DraftPickDTO`, `calculate_team_ratings_ttl`. Импорт `TEAM_ID_TO_ABBR` из `franchise_lineage` также перекрывается собственным заполненным словарём adapter на строке 218.
- `bot/services/percentile_rating_service.py`: `Any`, `EraRuleFlag` — очистить в перенесённом модуле, если подтвердится.
- `bot/analytics/rules/era_registry.py`: `Final`, `Optional` и импортированные `ERA_*_MASK`, не участвующие в вычислениях этого файла. Сами определения masks могут использоваться другими модулями.

Пустые старые реестры `*_HISTORICAL_REGISTRY`, `ALL_NBA_HISTORICAL_ROSTERS`, `MODERN_FRANCHISE_IDENTITIES`, `FRANCHISE_ERA_OVERHAULS`, `FRANCHISE_NAME_TO_TEAM_ID`, `CANONICAL_BENCHMARK_PROFILES` — compatibility-кандидаты. Некоторые экспортируются и импортируются тестами, где локально перекрываются вычисленным/тестовым словарём. В новой версии повтори поиск каждого имени и убери ложный API одновременно с импортами/exports. Не удаляй wrapper-функции из тех же файлов: они переадресуют вызовы к настоящей primary-БД.

Не перепутай пустой `TEAM_ID_TO_ABBR` в `franchise_lineage.py` с заполненным словарём в adapter: второй реально используется presentation и `schemas/team.py`. Разрыв этой зависимости заслуживает отдельного рефакторинга в нейтральный справочник, но не массового удаления всех упоминаний имени.

## C. Почему простое перемещение ИИ-файлов сломает приложение

Проверенные цепочки:

```text
main → loader → StubAIAnalyticsService → PercentileRatingService
main → handlers/player → AI DTO, AI formatter, AI keyboards
player callback → ai_season_select → loader.ai_analytics_service
handlers/compare → OfficialAnalyticsService.build_compare_payload
player cards / season reports / Advanced Stats → FeatureExtractor
grid_formatter → OfficialAnalyticsService.get_player_career_accolades
schemas/compare → ml_features.OfficialMetricsDTO + AIAnalyticsPayloadDTO
services/__init__, schemas/__init__, presentation/__init__, keyboards/__init__
    → eagerly re-export ordinary and AI components together
```

`FeatureExtractor` вычисляет обычные статистические метрики и одновременно собирает `PlayerFeatureVectorDTO`. `OfficialAnalyticsService` обслуживает реальные сравнения/награды и одновременно feature-vector/AI payload. `ml_features.py` содержит и обычный `OfficialMetricsDTO`, и ИИ-контракты.

В `HeadToHeadCompareDTO.llm_ai_verdict` сейчас обязательно присутствует ИИ-заглушка. `build_compare_payload` создаёт её с `is_ai_available=False`; основной сравнительный экран при этом не нуждается в этом verdict. Это лишняя структурная зависимость, а не основание удалять сравнения.

## D. Целевая структура и границы

Имена ниже — предложение для реализации; существующие файлы не перенесены.

```text
nba_bot/
  main.py
  bot/
    schemas/metrics.py                 # только OfficialMetricsDTO
    analytics/statistical_metrics.py  # обычные формулы, None/era guards
    services/player_comparison.py     # сравнение и карьерные достижения
    handlers/                         # без исследовательских веток
    ...                               # штатные archive/live/database функции
ai_lab/
  pyproject.toml                      # отдельный пакет и зависимости
  src/nba_model_lab/
    contracts.py                      # feature vector / inference DTO
    features.py                       # сборка feature vector
    services/base.py
    services/stub.py
    ratings.py                        # исследовательский percentile scoring
    presentation/                     # экспериментальные карточки, если нужны
    adapters/                         # чтение экспортированного набора данных
  tests/
  datasets/                           # игнорируются; без production-БД
  artifacts/                          # игнорируются; без весов в основном Git
deploy/
  ...
```

Пакет исследования не входит в базовые requirements, не инициализируется `loader` и не импортируется из `nba_bot`. Для первого этапа достаточно одностороннего экспорта нейтральных данных/DTO в versioned JSON/JSONL и отдельного адаптера лаборатории. Укажи версию схемы, единицы, season/competition, provenance, fetched_at, неизвестные значения и coverage. Не подменяй missing-data нулём или произвольным средним.

Лаборатория не получает права писать в production-БД. Если позже нужен общий математический пакет, выдели нейтральный минимальный пакет без Telegram, model/LLM-зависимостей и DB side effects. Не превращай его в ещё один обязательный research dependency основного бота. Путь к выгрузке должен задаваться явно; токены, пользовательские настройки и Telegram ID в датасет не экспортируются.

## E. Карта переноса

| Исходный файл/часть | Основной бот | Отдельная лаборатория |
|---|---|---|
| `services/base_ai_analytics.py` | Удалить imports/exports | Перенести исследовательский контракт; убрать ненужный alias |
| `services/stub_ai_analytics_service.py` | Не включать и не создавать | Сохранить как stub, честно обозначить отсутствие inference |
| `services/percentile_rating_service.py` | После удаления AI consumers убрать | Перенести scoring и его тесты; назвать детерминированным рейтингом |
| `schemas/rating.py` | Убрать после проверки consumers | Перенести исследовательские rating DTO |
| `schemas/ml_features.py` | Вынести `OfficialMetricsDTO` в `schemas/metrics.py` | FeatureVector, AI payload, legacy inference DTO — разобрать и перенести нужные |
| `analytics/feature_extractor.py` | Сохранить формулы `calculate_*`, `extract_*_metrics`, guards, переименовать нейтрально | Перенести `assemble_vector` и сборку модельного контекста |
| `services/official_analytics_service.py` | Сохранить `build_compare_payload`, `get_player_career_accolades`, нейтральную обработку метрик | `assemble_feature_vector` и исследовательскую сборку перенести отдельно |
| `schemas/compare.py` | Сохранить сравнение, убрать `llm_ai_verdict` и импорт AI DTO | При необходимости создать отдельный research comparison payload |
| `presentation/grid_formatter.py` | Сохранить таблицы, форматирование сравнения/архива/live | AI screen, rating card и относящиеся к ним tooltips перенести после анализа зависимостей |
| `handlers/player.py` | Удалить ai_* ветки и импорты; сохранить реальные отчёты | Экспериментальный UI не обязателен; не переносить весь обработчик |
| `keyboards/player.py` | Удалить AI paginator / AI keyboard / rating alias | Сохранить лишь нужный исследовательский UI отдельно |
| `handlers/glossary.py`, `keyboards/glossary.py` | Убрать AI back-links, сохранить справку и обычные return callbacks | Не копировать весь глоссарий без необходимости |
| `handlers/screen_request.py` | Убрать исследовательские actions из списка загрузки/лимитов | Собственная инфраструктура research UI, если он останется |
| `loader.py` | Только создание штатных объектов приложения | Своя composition root без production token |
| `__init__.py` services/schemas/analytics/presentation/keyboards | Минимальные нейтральные exports, без ИИ и циклических eager dependencies | Собственные exports |

`EraRegistry`, `EraRuleFlag`, `QualificationPolicy`, `SeasonLeagueContextDTO`, контексты лиги и `analytics/rules/*` не являются целиком ИИ. Они участвуют в обычных era-aware вычислениях, схемах, middleware и adapter. Сохрани необходимые основной статистике части; отдельно проверь, нужен ли startup-prewarm всех контекстов после извлечения scoring. Таблицы БД не удалять ради ускорения startup.

Отдельные дефекты лабораторной архитектуры, которые стоит исправить там:

- `assemble_feature_vector(player_id, season)` берёт current season stats/advanced, а `season` в основном задаёт подпись. Исторический season может получить вектор из другого периода. Использовать явно выбранный season для всех входов.
- `pace=100.0`, `team_win_pct=0.500` в сборке — подставленные константы, не доказанные наблюдения. Для исследовательского набора брать подтверждённый контекст или обозначать неизвестность.
- `get_ai_insight` по умолчанию выбирает `2024-25`, а TTL условно привязан к `>=2026`. Вынести политику текущего сезона и времени жизни; тестировать смену сезона.
- `is_ai_available=True` у stub и сообщения об обучении весов не подтверждают наличие модели. Не заявлять обучение/работоспособный inference без артефактов и проверок.
- `AwaitablePlayerRatingDTO` и синхронно-асинхронный API scoring реально используются внутри этого сервиса; это не мёртвый класс. При переносе можно упростить API отдельно, сохранив смысл и tests.

## F. Старые callbacks и чистая поставка

Старое сообщение Telegram может содержать `ai_insight`, `ai_insights`, `ai_seasons`, `ai_season_select` и `ai_season_*` back-link. Сейчас они остаются работоспособными. После удаления не оставляй пользователя с бесконечным spinner: обработай неподдерживаемое действие нейтральным ответом «Раздел недоступен в этой версии» и возвратом в карточку/меню. Общий fallback предпочтительнее постоянного списка ИИ-полей в коде базовой поставки. Проверить, что невалидное действие не вызывает внешний API и не инициализирует лабораторию.

Просто положить код в папку недостаточно. Определи отдельный deploy artifact с allowlist штатного приложения, требуемых зависимостей, необходимых служебных файлов и конфигурационных шаблонов. В него не входят `ai_lab`, её тесты, датасеты, веса и этот аудит. Формировать artifact в staging вне production; deployment не выполнять автоматически в рамках cleanup.

Проверить в распакованном artifact:

1. Каталога `ai_lab` и модельных пакетов нет.
2. Основное приложение импортируется и проходит startup smoke с placeholder token и тестовой БД даже при физически отсутствующем `ai_lab`.
3. В runtime-файлах и пользовательских текстах нет `AI LAB`, обещаний обучения нейросети, `AI Scouting Report`, `llm_ai_verdict`, `ai_analytics_service`, imports research package.
4. AST imports и module dependency test запрещают зависимость базового кода от лаборатории. Не использовать наивный поиск подстроки `ai`: он совпадает с aiogram, ai SQLite и обычными словами.
5. `aiogram`, `aiosqlite` и обычная математическая аналитика сохраняются. В нынешнем requirements нет отдельного model stack вроде torch/transformers: не объявляй удаление этих отсутствующих зависимостей выполненной работой.
6. Локальная primary-БД и её runtime-таблицы сохраняются; SQL backup/migration рассматриваются отдельно. В артефакт кодовой поставки не упаковывать `.env`, secrets, пользовательскую БД или backups.

## G. Скрипты, данные и схемы: что не считать мёртвым кодом

У инструментов свои точки входа, поэтому отсутствие импорта из бота не означает отсутствия использования. В inventory перечислены все 56 файлов инструментов; перед удалением любого проверь `__main__`, README-команды, вызовы через subprocess, тесты импорта и сохранённые manifests.

Особая ревизия старых путей нужна как минимум здесь:

- `scripts/create_device_handoff.py:17` копирует `nba_bot/nba_bot.db` и `nba_bot/data/nba.sqlite`, а не нынешнюю primary. Это старый CLI, который требует явно выбранного источника или вывода из эксплуатации.
- `scripts/audit_local_archive.py:117,133`, `audit_player_career_source.py:17`, `build_coverage_manifest.py:17`, `verify_local_sync_runtime.py:17` ориентированы на старую БД. Часть может намеренно проверять исходные legacy данные: определяй назначение, а не меняй строку пути вслепую.
- `nba_bot/scripts/ingest_open_nba_db.py` обслуживает импорт открытого source archive и использует Draft/Standings/Playoffs/TeamRatings repositories. Он не является мёртвым из-за отсутствия вызова из main.
- `build_nba_primary_prototype`, `build_nba_app_candidate`, `connect_archive_sections`, verified repair/apply/import/materialize/reconcile инструменты сохраняют воспроизводимость БД. Сначала установи, какие входят в действующую последовательность построения.

`nba_bot/data/nbaallelo.csv`, `bbgm_2023.json`, `bbgm_2025.json`, `nba.sqlite.gz` — source inputs, а не Python-модули. Их пригодность для текущего release и размещение вне deployment оцениваются отдельно; не стирай по отсутствию AST import. JSON в docs содержит provenance, coverage, планы импорта и проверочные данные. Удаление таких файлов может сломать восстановление/импорт, даже если экран их не читает.

ORM-модели регистрируются через `Base.metadata`, а многие таблицы читаются прямым SQL. Не удалять класс/таблицу только по отсутствию `Model(...)`. Не выполнять `DROP TABLE`, миграцию удалений или модификацию production-БД в рамках статического cleanup.

## H. Порядок реализации

1. Зафиксировать свежую исходную версию и изменения коллеги. Работать в отдельной ветке/worktree, не менять его незакоммиченные файлы. Определить общий merge base.
2. Сначала выделить нейтральные метрики/DTO/сравнение, не меняя числа и правила missing-data. Обновить imports и сравнение без обязательного AI verdict.
3. Перенести исследовательские компоненты и относящиеся к ним тесты в `ai_lab`. Удалить startup objects, imports/exports, AI ветки и back-links из базового приложения.
4. Затем выполнить малые удаления из A/B: сначала отдельные imports/functions, затем shim/legacy modules. Каждая группа — самостоятельный reviewable diff с доказательством отсутствия потребителей.
5. Добавить независимую сборку основного deploy artifact и smoke/architecture checks с отсутствующей лабораторией. Не использовать один environment и один requirements для двух независимых проектов.
6. Полный прогон на изолированной согласованной копии актуальной БД, с запретом сети; отдельно tests исследовательского пакета. Не переносить результаты прежнего release на новую версию.
7. Обновить README.md и ОПИСАНИЕ_ПРОЕКТА.txt, сохраняя разделы 1–7. Описать конечную архитектуру, что удалено/перенесено, какие данные/пути сохранены, реальные проверки и ограничения. Для push/restart опираться на актуальное поручение пользователя, не считать данный аудит уже развёрнутой очисткой.

## I. Приёмка и тесты

- Карточка игрока, текущие/исторические сезоны, карьерные итоги, Game Log, Advanced Stats, оба режима сравнения, глоссарий и команды работают с прежними подтверждёнными данными.
- ИИ-кнопок и текстов нет в главном меню, карточках, справке, сравнении и пользовательских ошибках. Скрытые/старые callbacks не открывают лабораторию.
- Извлечение ИИ не меняет статистические формулы, единицы, era guards, None, нулевые реальные значения и distinction Regular/Playoffs/PreSeason.
- Контроль чисел сравнения и карьерных наград выполняется fixture/reference tests; тесты actual archive отдельно от unit fixtures.
- Новый AST/import-boundary test проверяет именно пакеты и identifiers, не произвольную подстроку `ai`.
- Основной startup не требует research directory или research dependencies; service construction не происходит через eager package imports.
- Tools/importers проходят smoke с безопасными временными путями и понятным отказом на старые/несуществующие источники. Не запускать write-importer против production для проверки его использования.
- Полный pytest прогон выполняется на реальной изолированной копии schema+archive данных. Схема создаётся штатным init_db до тестов там, где runner ещё этого не делает. Нельзя менять тестовые ожидания или скрывать failures, чтобы считать cleanup успешным.
- DB compatibility подтверждается отдельными checks, если изменены модели/importers; при чистом удалении imports без SQL изменений не объявляй миграцию БД выполненной.

Существующие тесты, которые нужно разделить/перенести: `test_ai_analytics_screen.py`, `test_percentile_rating.py`, `test_rating_audit.py`, E2E `test_rating_flow.py`, `test_ai_analytics_glossary_roundtrip.py`, fixture `rating_view.py`. Смешанные `test_archive_and_features.py`, `test_grid_exhaustion.py`, `test_ui_purity_sprint651.py`, compare/glossary tests нельзя переносить целиком без разбора: они также защищают обычные экраны.

## J. Что реально проверено при обновлении

- Исходное дерево upstream `398ba60`: 407 файлов; 360/360 Python AST без syntax errors; 2576 определений. Реестр и SHA256 заново построены.
- В исходниках проверены изменения относительно `00bb14c`, регистрации новых операций, consumers новых источников/экранов и сохранность прежних dead-code кандидатов. Импорт-граф консервативный; это не coverage всех runtime-ветвей.
- Новый изолированный адресный прогон: **38 passed / 0 failed**, файлы `test_finance_and_team_history.py`, `test_active_background_sources.py`, `test_stats_only_live.py`, `test_ai_analytics_screen.py`. Последний исключает один archive-dependent случай `test_retired_legends_seasons_loading_and_deduplication`, поскольку использована минимальная БД. Нельзя выдавать этот прогон за полный suite или проверку actual archive.
- XML: `nba_bot/data/staging/audit-refresh-tests.xml`; точные случаи и время — в обновлённом inventory. Production и внешняя сеть не использованы; штатный init_db применён runner только к тестовой копии.
- Прежние 12 passed/2 failed и повтор чистых 12 случаев относятся к старому снимку и не являются результатом текущей версии. Прежние большие suite/startup/DB-проверки в документах upstream также не повторены здесь.
- Код коллеги скопирован; очистка и AI extraction пока не реализованы. Рабочая БД/.env не изменены этой операцией, бот не перезапущен. Совместимость актуальной локальной БД и ручные Telegram flows заново не проверялись.

## K. Полный пофайловый реестр

Реестр заменён для свежего source tree. «Сохранить» не доказывает отсутствие лишних функций внутри файла; решения A/B/E имеют приоритет. Подробные symbols/строки/consumers — в JSON inventory.

| Файл | Статическая роль | Определений | Решение |
|---|---|---:|---|
| `.gitignore` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `AGENTS.md` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `LICENSE` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `README.md` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `deploy/environment.example` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `deploy/nba-bot.service` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/archive_structure_audit.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/career_source_audit.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/coverage_manifest.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/historical_reference_facts.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/historical_reference_sources.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/historical_sample_audit.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/live-recovery-test-results.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/local-sync-final-test-nodes.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/local-sync-first-test-nodes.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/local_archive_audit.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/local_sync_runtime_verification.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/pipeline-test-results.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/pipeline_architecture_plan.md` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/player_game_source_audit.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/player_season_import_plan.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/postgame-startup-checks.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/postgame-test-nodes.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/postgame-test-results.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/primary-restored-full-test-results.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/primary-restored-target-test-nodes.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/real_cdn_probe.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/real_nba_sources_probe.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/source_trust_exclusions.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/unification-database-results.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/unification-preservation-checks.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/unification-test-nodes.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `docs/unification-test-results.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `manifest.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/.env.example` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/bot/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/analytics/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/analytics/feature_extractor.py` | Импорт из приложения | 13 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/analytics/glossary.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/metric_availability.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/analytics/rules/all_defensive_history.py` | Импорт из приложения | 0 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/all_nba_history.py` | Импорт из приложения | 0 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/all_rookie_history.py` | Импорт из приложения | 0 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/all_star_history.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/awards_history.py` | Импорт из приложения | 0 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/championships_history.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/data/__init__.py` | Статический импорт не найден | 0 | Кандидат: пустой пакет, см. A |
| `nba_bot/bot/analytics/rules/draft_history.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/era_flags.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/era_registry.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/franchise_lineage.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/playoffs_history.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/qualifier_rules.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/standings_history.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/rules/team_ratings_history.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/analytics/season_context.py` | Импорт из приложения | 10 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/config.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/database/archive_read_repository.py` | Импорт из приложения | 21 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/base.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/career_integrity.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/models.py` | Импорт из приложения | 35 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/primary_history.py` | Импорт из приложения | 13 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/database/repositories/all_star_repository.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/archive.py` | Импорт из приложения | 9 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/base.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/champion_roster_repository.py` | Только тестовые импорты | 6 | Кандидат legacy; проверить контракт теста, см. A |
| `nba_bot/bot/database/repositories/draft_repository.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/honors_repository.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/league_context_repository.py` | Импорт из приложения | 12 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/player.py` | Импорт из приложения | 8 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/player_game_logs.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/playoffs_repository.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/season_roster.py` | Импорт из приложения | 18 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/standings_repository.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/sync.py` | Импорт из приложения | 23 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/team.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/team_ratings_repository.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/repositories/user_preference_repository.py` | Импорт из приложения | 12 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/schema_migrations.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/season_player_context.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/session.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/team_metadata.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/write_operations.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/database/writer.py` | Импорт из приложения | 15 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/handlers/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/handlers/archive.py` | Импорт из приложения | 17 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/handlers/common.py` | Импорт из приложения | 9 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/handlers/compare.py` | Импорт из приложения | 18 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/handlers/glossary.py` | Импорт из приложения | 6 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/handlers/player.py` | Импорт из приложения | 18 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/handlers/scoreboard.py` | Импорт из приложения | 10 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/handlers/screen_request.py` | Импорт из приложения | 9 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/handlers/team.py` | Импорт из приложения | 23 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/keyboards/__init__.py` | Импорт из приложения | 1 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/keyboards/archive.py` | Импорт из приложения | 21 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/keyboards/common.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/keyboards/compare.py` | Только тестовые импорты | 0 | Кандидат shim; сначала изменить потребителей, см. A |
| `nba_bot/bot/keyboards/glossary.py` | Импорт из приложения | 3 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/keyboards/player.py` | Импорт из приложения | 17 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/keyboards/scoreboard.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/keyboards/team.py` | Импорт из приложения | 12 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/loader.py` | Импорт из приложения | 0 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/middlewares/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/middlewares/data_status.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/middlewares/db.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/middlewares/live_view.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/middlewares/throttling.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/presentation/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/presentation/compare_context.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/presentation/grid_formatter.py` | Импорт из приложения | 42 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/presentation/media_preview.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/presentation/playoff_stage.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/schemas/archive.py` | Импорт из приложения | 28 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/compare.py` | Импорт из приложения | 2 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/schemas/finance.py` | Импорт из приложения | 13 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/glossary.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/leaders.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/league_context.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/ml_features.py` | Импорт из приложения | 4 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/schemas/player.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/player_game_batch.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/rating.py` | Импорт из приложения | 2 | Перенести в отдельную лабораторию, см. E |
| `nba_bot/bot/schemas/scoreboard.py` | Импорт из приложения | 13 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/stats.py` | Импорт из приложения | 20 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/sync.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/team.py` | Импорт из приложения | 17 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/schemas/user_preference.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/services/active_advanced_batch.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/active_career_source.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/active_player_batch.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/background_sync.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/base_ai_analytics.py` | Импорт из приложения | 4 | Перенести в отдельную лабораторию, см. E |
| `nba_bot/bot/services/base_stats_provider.py` | Импорт из приложения | 24 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/cache_service.py` | Импорт из приложения | 21 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/coverage_schedule.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/durable_live_scheduler.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/finance.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/league_leaders.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/live_cdn.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/live_daemon.py` | Импорт из приложения | 18 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/live_policy.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/live_refresh_router.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/live_screen_updates.py` | Импорт из приложения | 13 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/local_stats_provider.py` | Импорт из приложения | 33 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/nba_api_adapter.py` | Импорт из приложения | 95 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/official_analytics_service.py` | Импорт из приложения | 7 | Разделить основной код и исследовательские части, см. E |
| `nba_bot/bot/services/operational_monitor.py` | Импорт из приложения | 6 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/percentile_rating_service.py` | Импорт из приложения | 20 | Перенести в отдельную лабораторию, см. E |
| `nba_bot/bot/services/pilot_metrics.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/player_batch_validation.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/player_game_batch.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/player_search.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/player_stats_sync.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/player_status_sync.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/postgame_refresh.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/raw_boxscore.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/recent_player_games.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/refresh_cooldown.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/request_budget.py` | Импорт из приложения | 5 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/screen_data_status.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/source_observation.py` | Импорт из приложения | 2 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/source_policy.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/stats_live.py` | Импорт из приложения | 9 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/stub_ai_analytics_service.py` | Импорт из приложения | 4 | Перенести в отдельную лабораторию, см. E |
| `nba_bot/bot/services/sync_sources.py` | Импорт из приложения | 7 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/team_history.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/team_metadata_source.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/services/team_stats_batch.py` | Импорт из приложения | 4 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/bot/utils/__init__.py` | Импорт из приложения | 0 | Проверить exports; не удалять пакет автоматически |
| `nba_bot/bot/utils/transliteration.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/data/bbgm_2023.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/bbgm_2025.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/nba.sqlite.gz` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/nbaallelo.csv` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/source_evidence/boxscore-0012600033-v2-781e0bb1fcf1.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/source_evidence/boxscore-0012600033-v3-5285e3ad886c.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/sources/finance-source-reconciliation-20261010.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/data/sources/player-status-events-20261009.json` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/main.py` | Импорт из приложения | 3 | Сохранить; точечные кандидаты проверять по A/B |
| `nba_bot/pytest.ini` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/requirements.txt` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `nba_bot/scripts/__init__.py` | Служебный инструмент/пакет | 0 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/backup_primary.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/bootstrap_primary_player_identity.py` | Служебный инструмент/пакет | 3 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/check_historical_load.py` | Служебный инструмент/пакет | 3 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/check_runtime_health.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/classify_player_catalog.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/connect_archive_sections.py` | Служебный инструмент/пакет | 11 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/fetch_season_ground_truth.py` | Служебный инструмент/пакет | 0 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/import_current_membership.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/import_official_event_awards.py` | Служебный инструмент/пакет | 3 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/import_official_finals.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/import_official_guide.py` | Служебный инструмент/пакет | 11 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/import_official_recaps.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/import_player_status_evidence.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/ingest_open_nba_db.py` | Служебный инструмент/пакет | 8 | Проверить старые пути БД и назначение, см. G |
| `nba_bot/scripts/ingest_season_official_data.py` | Служебный инструмент/пакет | 24 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/materialize_historical_identity.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/materialize_player_impact.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/materialize_team_metadata.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/prepare_b2b_catalogue.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/reconcile_archive_players.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/revalidate_scoreboards.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/review_player_statuses.py` | Служебный инструмент/пакет | 8 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/scripts/seed_database.py` | Служебный инструмент/пакет | 0 | Сохранить CLI/importer; не запускать против production ради аудита |
| `nba_bot/test_search.py` | Тест/fixture/ручная проверка | 1 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/conftest.py` | Тест/fixture/ручная проверка | 35 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_ai_analytics_glossary_roundtrip.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_archive_flows.py` | Тест/fixture/ручная проверка | 20 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_archive_honors_flows.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_bot_flows.py` | Тест/fixture/ручная проверка | 10 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_boxscore_flows.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_common_menu_spravka.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_compare_modes_flow.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_draft_and_accolades_flows.py` | Тест/fixture/ручная проверка | 11 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_navigation_main_menu.py` | Тест/fixture/ручная проверка | 13 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_player_card_flows.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_player_recent_games_navigation.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_rating_flow.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_real_world_ground_truth.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_scoreboard_and_favorites_flows.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_sprint5_flows.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_team_hub_flows.py` | Тест/fixture/ручная проверка | 28 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/e2e/test_ui_and_playoffs_flows.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/fixtures/__init__.py` | Тест/fixture/ручная проверка | 0 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/fixtures/archive_contract.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/fixtures/rating_view.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/fixtures/seed_all_nba_data.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/fixtures/seed_archive_data.py` | Тест/fixture/ручная проверка | 0 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/fixtures/seed_league_context.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_adaptive_cache_scoreboard.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_advanced_stats_cache.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_archive_repository.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_background_sync_worker.py` | Тест/fixture/ручная проверка | 22 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_boxscore_cache.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_cache_service.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_comparison_and_cache.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_connected_archive_sections.py` | Тест/fixture/ручная проверка | 20 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_durable_sync_storage.py` | Тест/fixture/ручная проверка | 15 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_friend_archive_regressions.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_historical_concurrency.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_historical_rosters_cache.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_league_context_repository.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_live_boxscore_transition.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_live_pipeline_recovery.py` | Тест/fixture/ручная проверка | 50 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_local_stats_provider.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_local_sync_pipeline.py` | Тест/fixture/ручная проверка | 23 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_official_screenshot_coverage.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_pilot_all_team_seasons.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_pilot_official_finals.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_pipeline_architecture.py` | Тест/fixture/ручная проверка | 41 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_player_status_evidence.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_postgame_player_team_pipeline.py` | Тест/fixture/ручная проверка | 13 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_primary_routing_contract.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_production_write_routing.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_repositories.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_season_roster_storage.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_sqlite_writer_concurrency.py` | Тест/fixture/ручная проверка | 25 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_standings_unknown_rank.py` | Тест/fixture/ручная проверка | 1 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_stats_only_publication.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_status_and_scoreboard_recovery.py` | Тест/fixture/ручная проверка | 11 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_targeted_history_repairs.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_team_features.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_team_ratings_cache_flow.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/integration/test_user_preference_repository.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_active_background_sources.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_ai_analytics_screen.py` | Тест/fixture/ручная проверка | 10 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_all_defensive_history.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_all_nba_purity.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_all_rookie_history.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_all_star_formats.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_all_star_history_clean.py` | Тест/fixture/ручная проверка | 18 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_archive_and_features.py` | Тест/fixture/ручная проверка | 10 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_archive_live_database_merge.py` | Тест/fixture/ручная проверка | 10 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_archive_on_off_coverage.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_autonomous_drafts.py` | Тест/fixture/ручная проверка | 11 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_autonomous_standings.py` | Тест/fixture/ручная проверка | 13 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_awards_2023_24_rectification.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_awards_history.py` | Тест/fixture/ручная проверка | 14 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_boxscore_grid.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_boxscore_no_hom_mock.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_boxscore_schemas.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_boxscore_sorting.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_bracket_filtering_fix.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_circuit_breaker.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_compare_career_and_season.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_compare_career_totals_and_weight_format.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_compare_glossary_context.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_comparison_table_width.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_draft_history.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_era_rules.py` | Тест/fixture/ручная проверка | 16 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_era_safe_stats.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_exhaustive_numbers.py` | Тест/fixture/ручная проверка | 11 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_finance_and_team_history.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_four_screenshot_reports.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_franchise_lineage.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_game_detail_linescore.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_gamelog_fallback_ux.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_glossary.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_grid_exhaustion.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_grid_team_preseason_width.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_ground_truth_seeder.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_h2h_accolades_and_team_rings.py` | Тест/fixture/ручная проверка | 11 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_historical_reference_sample.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_historical_stage_descriptor.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_historical_standings.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_historical_team_ratings_ground_truth.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_live_and_nightly_sync.py` | Тест/fixture/ручная проверка | 13 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_live_cdn_boxscore.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_live_scoreboard_quarters_sum.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_live_scoreboard_real_parsing.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_local_sync_migration.py` | Тест/fixture/ручная проверка | 1 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_media_link_preview.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_official_guide_columns.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_official_ingest_pipeline.py` | Тест/fixture/ручная проверка | 13 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_percentile_rating.py` | Тест/fixture/ручная проверка | 18 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_pilot_backup_and_health.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_pilot_schema_migration.py` | Тест/fixture/ручная проверка | 1 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_pilot_source_policy.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_player_card_usg_and_tooltips.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_player_career_accolades.py` | Тест/fixture/ручная проверка | 10 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_player_career_percentages_integrity.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_player_game_batch.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_player_recent_games_transport.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_player_search.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_playoffs_full_rounds.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_playoffs_keyboard_global_persistence.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_playoffs_summary.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_pre_1983_playoffs_brackets.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_preseason_isolation.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_preseason_live_scoreboard.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_primary_archive_integration.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_primary_db_only_historical_reads.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_rating_audit.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_retired_and_fsm_guards.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_runtime_regressions.py` | Тест/fixture/ручная проверка | 17 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_scale_5k_hardening.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_scoreboard_circuit_breaker_resilience.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_scoreboard_grid.py` | Тест/fixture/ручная проверка | 6 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_scoreboard_pregame_ttl.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_scoreboard_schemas.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_scoreboard_timezone_rectification.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_season_2025_26_button_guards.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_season_2025_26_guards.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_season_player_context.py` | Тест/fixture/ручная проверка | 1 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_source_trust_guard.py` | Тест/fixture/ручная проверка | 2 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_sprint5_core.py` | Тест/fixture/ручная проверка | 14 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_stability_audit.py` | Тест/fixture/ручная проверка | 22 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_standings_dedup_and_historical_divisions.py` | Тест/fixture/ручная проверка | 9 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_stats_adapter.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_stats_only_live.py` | Тест/fixture/ручная проверка | 11 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_status_identity_review.py` | Тест/fixture/ручная проверка | 14 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_team_advanced_stats_fallback.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_team_ratings_ground_truth.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_team_ratings_leaderboard.py` | Тест/fixture/ручная проверка | 14 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_team_schemas.py` | Тест/fixture/ручная проверка | 7 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_team_stats_batch.py` | Тест/fixture/ручная проверка | 8 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_timeline_seasons_2024_2026.py` | Тест/fixture/ручная проверка | 10 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_trade_splits.py` | Тест/fixture/ручная проверка | 3 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_transliteration.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_ui_data_integrity.py` | Тест/fixture/ручная проверка | 26 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_ui_grid.py` | Тест/fixture/ручная проверка | 12 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_ui_purity_sprint651.py` | Тест/fixture/ручная проверка | 14 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_unified_formatting.py` | Тест/fixture/ручная проверка | 4 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_verified_archive_release.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_zero_hallucination_integrity.py` | Тест/fixture/ручная проверка | 13 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `nba_bot/tests/unit/test_zero_synthetic_mocks_audit.py` | Тест/fixture/ручная проверка | 5 | Сохранить защиту поведения; смешанные AI-сценарии разделить |
| `scripts/apply_friend_corrections.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/apply_targeted_history_repairs.py` | Служебный инструмент/пакет | 4 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/apply_verified_archive.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/audit_archive_structure.py` | Служебный инструмент/пакет | 2 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/audit_b2b_readiness.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/audit_historical_sample.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/audit_local_archive.py` | Служебный инструмент/пакет | 2 | Проверить старые пути БД и назначение, см. G |
| `scripts/audit_player_career_source.py` | Служебный инструмент/пакет | 5 | Проверить старые пути БД и назначение, см. G |
| `scripts/audit_player_game_source.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/build_coverage_manifest.py` | Служебный инструмент/пакет | 3 | Проверить старые пути БД и назначение, см. G |
| `scripts/build_nba_app_candidate.py` | Служебный инструмент/пакет | 9 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/build_nba_primary_prototype.py` | Служебный инструмент/пакет | 4 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/compose_nba_archive_sources.py` | Служебный инструмент/пакет | 13 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/create_device_handoff.py` | Служебный инструмент/пакет | 1 | Проверить старые пути БД и назначение, см. G |
| `scripts/fetch_audit_references.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/fetch_nbadb_snapshot.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/fetch_player_game_source.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/fetch_player_totals_source.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/fetch_season_ground_truth.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/import_player_seasons.py` | Служебный инструмент/пакет | 5 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/import_verified_careers.py` | Служебный инструмент/пакет | 6 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/import_verified_wilt.py` | Служебный инструмент/пакет | 5 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/merge_archive_live_database.py` | Служебный инструмент/пакет | 8 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/migrate_local_sync_storage.py` | Служебный инструмент/пакет | 3 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/probe_local_sync_sources.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/probe_nba_access.py` | Служебный инструмент/пакет | 3 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/repair_verified_archive.py` | Служебный инструмент/пакет | 4 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/request_bot_console_shutdown.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/run_isolated_tests.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/stage_player_seasons.py` | Служебный инструмент/пакет | 4 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/update_local_sync_coverage.py` | Служебный инструмент/пакет | 1 | Сохранить CLI/importer; не запускать против production ради аудита |
| `scripts/verify_local_sync_runtime.py` | Служебный инструмент/пакет | 1 | Проверить старые пути БД и назначение, см. G |
| `tgbot.py` | Импорт из приложения | 1 | Сохранить; точечные кандидаты проверять по A/B |
| `Логика обновления Real Life.docx` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |
| `ОПИСАНИЕ_ПРОЕКТА.txt` | Ресурс/данные/конфигурация | 0 | Сохранить evidence/источник; включение в deploy оценить отдельно |

Проверка реестра: 407 уникальных исходных файлов; 360 Python AST. Аудит и его inventory не входят в исходное дерево upstream.
