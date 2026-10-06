"""Database seeding script: populates SQLite database with teams, players, archive, and league context."""
import argparse
import asyncio
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import json

from nba_api.stats.static import players as nba_players, teams as nba_teams

from bot.analytics.rules.all_defensive_history import ALL_DEFENSIVE_HISTORICAL_REGISTRY
from bot.analytics.rules.all_nba_history import ALL_NBA_HISTORICAL_ROSTERS
from bot.analytics.rules.all_rookie_history import ALL_ROOKIE_HISTORICAL_REGISTRY
from bot.analytics.rules.all_star_history import ALL_STAR_HISTORICAL_REGISTRY
from bot.analytics.rules.draft_history import get_historical_draft
from bot.analytics.rules.playoffs_history import CURATED_PLAYOFFS_SERIES
from bot.analytics.rules.standings_history import get_historical_standings
from bot.database.repositories.all_star_repository import AllStarRepository
from bot.database.career_integrity import clean_career_record
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.champion_roster_repository import ChampionRosterRepository
from bot.database.repositories.draft_repository import DraftRepository
from bot.database.repositories.honors_repository import HonorsRepository
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.playoffs_repository import PlayoffsRepository
from bot.database.repositories.standings_repository import StandingsRepository
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.team_ratings_repository import TeamRatingsRepository
from bot.database.seed_archive_data import HISTORICAL_SEASONS
from bot.database.seed_league_context import seed_league_context_data
from bot.database.session import get_session, init_db

# 30 NBA Teams Conference & Division metadata mapping
TEAM_CONFERENCE_DIVISION: dict[str, tuple[str, str]] = {
    # Eastern Conference
    # Atlantic
    "BOS": ("East", "Atlantic"),
    "BKN": ("East", "Atlantic"),
    "NYK": ("East", "Atlantic"),
    "PHI": ("East", "Atlantic"),
    "TOR": ("East", "Atlantic"),
    # Central
    "CHI": ("East", "Central"),
    "CLE": ("East", "Central"),
    "DET": ("East", "Central"),
    "IND": ("East", "Central"),
    "MIL": ("East", "Central"),
    # Southeast
    "ATL": ("East", "Southeast"),
    "CHA": ("East", "Southeast"),
    "MIA": ("East", "Southeast"),
    "ORL": ("East", "Southeast"),
    "WAS": ("East", "Southeast"),

    # Western Conference
    # Northwest
    "DEN": ("West", "Northwest"),
    "MIN": ("West", "Northwest"),
    "OKC": ("West", "Northwest"),
    "POR": ("West", "Northwest"),
    "UTA": ("West", "Northwest"),
    # Pacific
    "GSW": ("West", "Pacific"),
    "LAC": ("West", "Pacific"),
    "LAL": ("West", "Pacific"),
    "PHX": ("West", "Pacific"),
    "SAC": ("West", "Pacific"),
    # Southwest
    "DAL": ("West", "Southwest"),
    "HOU": ("West", "Southwest"),
    "MEM": ("West", "Southwest"),
    "NOP": ("West", "Southwest"),
    "SAS": ("West", "Southwest"),
}


async def seed_teams(team_repo: TeamRepository) -> int:
    """Fetch teams from nba_api and seed teams table via TeamRepository.

    Args:
        team_repo: Initialized TeamRepository instance.

    Returns:
        Total number of teams in the database.
    """
    raw_teams = nba_teams.get_teams()
    print(f"📦 Загрузка команд из nba_api: получено {len(raw_teams)} клубов.")

    teams_data = []
    for t in raw_teams:
        abbr = t["abbreviation"]
        conf, div = TEAM_CONFERENCE_DIVISION.get(abbr, ("Unknown", "Unknown"))
        teams_data.append({
            "id": t["id"],
            "full_name": t["full_name"],
            "abbreviation": abbr,
            "conference": conf,
            "division": div,
        })

    await team_repo.bulk_upsert(teams_data)
    count = await team_repo.count()
    print(f"✅ Таблица teams успешно заполнена: {count} записей.")
    return count


async def seed_players(player_repo: PlayerRepository) -> int:
    """Fetch players and seed players table via PlayerRepository with bio and career totals.

    Args:
        player_repo: Initialized PlayerRepository instance.

    Returns:
        Total number of players in the database.
    """
    nba_sqlite_path = PROJECT_ROOT / "data" / "nba.sqlite"
    if nba_sqlite_path.exists():
        import sqlite3
        print(f"📦 Загрузка игроков с полной биографией и карьерой из {nba_sqlite_path.name}...")
        with sqlite3.connect(str(nba_sqlite_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM player;").fetchall()
            players_data = [dict(r) for r in rows]
    else:
        raw_players = nba_players.get_players()
        print(f"📦 Загрузка игроков из nba_api: получено {len(raw_players)} баскетболистов.")
        players_data = []
        for p in raw_players:
            players_data.append({
                "id": p["id"],
                "full_name": p["full_name"],
                "first_name": p.get("first_name", ""),
                "last_name": p.get("last_name", ""),
                "is_active": bool(p.get("is_active", False)),
                "team_id": p.get("team_id"),
                "position": "N/A",
                "jersey": "N/A",
                "height": "N/A",
                "weight": "N/A",
                "draft_info": "Не выбран на драфте",
                "college": "N/A",
                "pts_career": None,
                "reb_career": None,
                "ast_career": None,
                "gp_career": None,
            })

    # Only seed source-backed identities; do not fabricate prospects or career totals.
    players_data = [clean_career_record(player) for player in players_data]

    await player_repo.bulk_upsert(players_data, chunk_size=500)
    count = await player_repo.count()
    print(f"✅ Таблица players успешно заполнена: {count} записей.")
    return count


async def seed_archive(archive_repo: ArchiveRepository) -> int:
    """Seed historical seasons archive (1946–2026).

    Args:
        archive_repo: Initialized ArchiveRepository instance.

    Returns:
        Total number of historical season records.
    """
    print("⏳ Заполнение таблицы season_archives историческими данными...")
    await archive_repo.bulk_upsert(HISTORICAL_SEASONS)
    count = await archive_repo.count()
    print(f"✅ Таблица season_archives успешно заполнена: {count} записей.")
    return count


async def seed_drafts(draft_repo: DraftRepository) -> int:
    """Seed all historical NBA drafts (1947–2026) with authentic picks."""
    print("⏳ Заполнение таблицы historical_draft_picks (1947–2026)...")
    nba_sqlite_path = PROJECT_ROOT / "data" / "nba.sqlite"
    if nba_sqlite_path.exists():
        import sqlite3
        with sqlite3.connect(str(nba_sqlite_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM draft_history;").fetchall()
            picks_data = []
            for r in rows:
                yr = int(r["draft_year"] or r["season_year"] or 2000)
                picks_data.append({
                    "season": f"{yr}-{str(yr+1)[2:]}",
                    "draft_year": yr,
                    "overall_pick": int(r["overall_pick"] or 1),
                    "round_num": int(r["round_number"] or 1),
                    "team_id": int(r["team_id"] or 0),
                    "team_name": str(r["team_name"] or "Team"),
                    "team_tri": str(r["team_abbreviation"] or "NBA"),
                    "player_id": int(r["player_id"] or 0),
                    "player_name": str(r["player_name"] or "Unknown"),
                    "organization": str(r["organization"] or "NCAA"),
                })
    else:
        picks_data = []
        for yr in range(1947, 2027):
            season_str = f"{yr}-{str(yr + 1)[2:]}"
            draft = get_historical_draft(season_str)
            if draft:
                for p in draft.picks:
                    picks_data.append({
                        "season": season_str,
                        "draft_year": yr,
                        "overall_pick": p.overall_pick,
                        "round_num": p.round_num,
                        "team_id": p.team_id,
                        "team_name": p.team_name,
                        "team_tri": p.team_tri,
                        "player_id": p.player_id,
                        "player_name": p.player_name,
                        "organization": p.organization,
                    })
    count = await draft_repo.bulk_upsert(picks_data)
    print(f"✅ Таблица historical_draft_picks успешно заполнена: {count} записей.")
    return count


def resolve_playoff_round_slug(round_name: str) -> tuple[str, int]:
    """Determine round_slug and round_order from a playoff round title."""
    nl = round_name.strip().lower()
    if "final" in nl and not any(k in nl for k in ("ecf", "wcf", "conf", "конф", "semi", "1/2", "cs", "edf", "wdf", "division", "дифинал")):
        return ("finals", 1)
    if any(k in nl for k in ("ecf", "wcf", "conf", "конф", "cf", "edf", "wdf", "division final", "df", "дифинал")):
        return ("conf_finals", 2)
    if any(k in nl for k in ("semi", "1/2", "cs", "sem", "2nd")):
        return ("semis", 3)
    if any(k in nl for k in ("round 1", "round1", "1-й раунд", "1st", "r1")):
        return ("round1", 4)
    return ("other", 5)


async def seed_playoffs(playoffs_repo: PlayoffsRepository) -> int:
    """Seed all curated and historical NBA playoff series (1947–2026)."""
    print("⏳ Заполнение таблицы historical_playoffs_series...")
    series_data = []

    # 1. Full 80 seasons from all_playoffs_series.json
    all_json_path = PROJECT_ROOT / "bot" / "analytics" / "rules" / "data" / "all_playoffs_series.json"
    if all_json_path.exists():
        try:
            with open(all_json_path, "r", encoding="utf-8") as f:
                all_data = json.load(f)
            for season_str, series_list in all_data.items():
                for s in series_list:
                    series_data.append({
                        "season": season_str,
                        "round_slug": s["round_slug"],
                        "round_name": s["round_name"],
                        "round_order": s["round_order"],
                        "team_home_tri": s["team_home_tri"],
                        "team_away_tri": s["team_away_tri"],
                        "score": s["score"],
                        "winner_tri": s["winner_tri"],
                    })
        except Exception as exc:
            print(f"⚠️ Ошибка чтения all_playoffs_series.json: {exc}")

    # 2. Curated landmark series fallback / override
    if not series_data:
        for season, series_list in CURATED_PLAYOFFS_SERIES.items():
            for s in series_list:
                slug, order = resolve_playoff_round_slug(s.round_name)
                series_data.append({
                    "season": season,
                    "round_slug": slug,
                    "round_name": s.round_name,
                    "round_order": order,
                    "team_home_tri": s.team_1,
                    "team_away_tri": s.team_2,
                    "score": s.score,
                    "winner_tri": s.winner,
                })

    count = await playoffs_repo.bulk_upsert(series_data)
    print(f"✅ Таблица historical_playoffs_series успешно заполнена: {count} записей.")
    return count


async def seed_honors(honors_repo: HonorsRepository) -> int:
    """Seed historical All-NBA, All-Defensive, and All-Rookie honor rosters."""
    print("⏳ Заполнение таблицы historical_honors_rosters...")
    honors_data = []

    # 1. All-NBA
    for season, team_list in ALL_NBA_HISTORICAL_ROSTERS.items():
        for team in team_list:
            for p in team.players:
                honors_data.append({
                    "award_type": "all_nba",
                    "season": season,
                    "team_num": team.team_number,
                    "position": p.position or "F",
                    "player_id": p.player_id,
                    "player_name": p.full_name,
                    "team_tri": p.team_abbreviation or "NBA",
                })

    # 2. All-Defensive
    for season, def_team in ALL_DEFENSIVE_HISTORICAL_REGISTRY.items():
        for p in def_team.first_team:
            honors_data.append({
                "award_type": "all_defensive",
                "season": season,
                "team_num": 1,
                "position": getattr(p, "position", "F") or "F",
                "player_id": p.player_id,
                "player_name": p.full_name,
                "team_tri": getattr(p, "team_name", "NBA") or "NBA",
            })
        for p in def_team.second_team:
            honors_data.append({
                "award_type": "all_defensive",
                "season": season,
                "team_num": 2,
                "position": getattr(p, "position", "F") or "F",
                "player_id": p.player_id,
                "player_name": p.full_name,
                "team_tri": getattr(p, "team_name", "NBA") or "NBA",
            })

    # 3. All-Rookie
    for season, rookie_team in ALL_ROOKIE_HISTORICAL_REGISTRY.items():
        for p in rookie_team.players:
            honors_data.append({
                "award_type": "all_rookie",
                "season": season,
                "team_num": 1,
                "position": getattr(p, "position", "F") or "F",
                "player_id": p.player_id,
                "player_name": p.full_name,
                "team_tri": getattr(p, "team_name", "NBA") or "NBA",
            })

    count = await honors_repo.bulk_upsert(honors_data)
    print(f"✅ Таблица historical_honors_rosters успешно заполнена: {count} записей.")
    return count


async def seed_all_star(all_star_repo: AllStarRepository) -> tuple[int, int]:
    """Seed historical All-Star games and rosters."""
    print("⏳ Заполнение таблиц historical_all_star_games и historical_all_star_rosters...")
    games_data = []
    rosters_data = []

    for season, rec in ALL_STAR_HISTORICAL_REGISTRY.items():
        summary_dto = rec.to_summary_dto()
        games_data.append({
            "season": season,
            "game_date": f"{rec.year}-02",
            "host_city": rec.host_city,
            "arena": getattr(rec, "arena", None),
            "team_1_name": rec.team_1_name,
            "team_2_name": rec.team_2_name,
            "team_1_score": rec.team_1_score,
            "team_2_score": rec.team_2_score,
            "mvp_name": rec.mvp_name,
            "mvp_player_id": summary_dto.mvp_player_id,
        })
        if rec.rosters:
            for conf_name, conf_roster in rec.rosters.items():
                if hasattr(conf_roster, "starters") and conf_roster.starters:
                    for p in conf_roster.starters:
                        rosters_data.append({
                            "season": season,
                            "team_name": conf_name,
                            "player_id": p.player_id,
                            "player_name": p.full_name,
                            "team_tri": (p.team_name[:10] if p.team_name else "NBA"),
                            "is_starter": True,
                        })
                if hasattr(conf_roster, "reserves") and conf_roster.reserves:
                    for p in conf_roster.reserves:
                        rosters_data.append({
                            "season": season,
                            "team_name": conf_name,
                            "player_id": p.player_id,
                            "player_name": p.full_name,
                            "team_tri": (p.team_name[:10] if p.team_name else "NBA"),
                            "is_starter": False,
                        })

    g_count = await all_star_repo.bulk_upsert_games(games_data)
    r_count = await all_star_repo.bulk_upsert_rosters(rosters_data)
    print(f"✅ Таблицы All-Star успешно заполнены: {g_count} матчей, {r_count} игроков в ростерах.")
    return (g_count, r_count)


async def seed_standings(standings_repo: StandingsRepository) -> int:
    """Seed all historical NBA standings (1946–2026)."""
    print("⏳ Заполнение таблицы historical_standings (1946–2026)...")
    standings_data = []
    for yr in range(1946, 2027):
        season_str = f"{yr}-{str(yr + 1)[2:]}"
        st = get_historical_standings(season_str, use_db=False)
        if st:
            for conf_name, teams in [("East", st.east), ("West", st.west)]:
                for t in teams:
                    standings_data.append({
                        "season": season_str,
                        "conference": conf_name,
                        "rank": t.rank,
                        "team_id": t.team_id,
                        "team_name": t.team_name,
                        "abbreviation": t.abbreviation,
                        "wins": t.wins,
                        "losses": t.losses,
                        "win_pct": t.win_pct,
                        "games_back": t.games_back,
                        "streak": t.streak,
                        "l10": t.l10,
                    })
    count = await standings_repo.bulk_upsert(standings_data)
    print(f"✅ Таблица historical_standings успешно заполнена: {count} записей.")
    return count


async def seed_team_ratings(ratings_repo: TeamRatingsRepository) -> int:
    """Seed authentic physical team ratings for all historical seasons (1946–2026)."""
    from bot.analytics.rules.team_ratings_history import _load_precalculated_ratings
    print("⏳ Заполнение таблицы team_ratings (1946–2026)...")
    ratings_dict = _load_precalculated_ratings()
    flat_rows = []
    for s_id, s_teams in ratings_dict.items():
        flat_rows.extend(s_teams)
    total_inserted = await ratings_repo.bulk_upsert(flat_rows)
    print(f"✅ Таблица team_ratings успешно заполнена: {total_inserted} записей.")
    return total_inserted


async def seed_champions(champion_repo: ChampionRosterRepository) -> int:
    """Seed historical champion rosters (1947–2026)."""
    print("⏳ Заполнение таблицы historical_champion_rosters (1947–2026)...")
    json_path = PROJECT_ROOT / "bot" / "analytics" / "rules" / "data" / "all_historical_champion_rosters.json"
    if not json_path.exists():
        print("⚠️ Файл all_historical_champion_rosters.json не найден. Пропуск.")
        return 0
    with open(json_path, "r", encoding="utf-8") as f:
        roster_data = json.load(f)
    count = await champion_repo.bulk_upsert(roster_data)
    print(f"✅ Таблица historical_champion_rosters успешно заполнена: {count} записей.")
    return count


async def main(target: str = "all") -> None:
    """Initialize DB schema and run seeding for specified target.

    Args:
        target: Seeding target ('all', 'players', 'teams', 'archive', 'league_context', 'drafts', 'standings', 'playoffs', 'honors', 'all_star', 'ratings', 'champions').
    """
    print(f"🚀 Старт инициализации базы данных NBA (цель: {target})...")
    await init_db()
    print("✅ Схема базы данных (таблицы) успешно проверена/создана.")

    summary_lines = []

    async with get_session() as session:
        if target in ("all", "teams"):
            team_repo = TeamRepository(session)
            teams_count = await seed_teams(team_repo)
            summary_lines.append(f" - Команд (teams): {teams_count}")

        if target in ("all", "players"):
            player_repo = PlayerRepository(session)
            players_count = await seed_players(player_repo)
            summary_lines.append(f" - Игроков (players): {players_count}")

        if target in ("all", "archive"):
            archive_repo = ArchiveRepository(session)
            archive_count = await seed_archive(archive_repo)
            summary_lines.append(f" - Исторических сезонов (archives): {archive_count}")

        if target in ("all", "league_context"):
            league_context_count = await seed_league_context_data(session)
            summary_lines.append(f" - Контекст лиги (league_context): {league_context_count}")

        if target in ("all", "drafts"):
            draft_repo = DraftRepository(session)
            drafts_count = await seed_drafts(draft_repo)
            summary_lines.append(f" - Пиков драфта (historical_draft_picks): {drafts_count}")

        if target in ("all", "standings"):
            standings_repo = StandingsRepository(session)
            standings_count = await seed_standings(standings_repo)
            summary_lines.append(f" - Таблиц регулярки (historical_standings): {standings_count}")

        if target in ("all", "playoffs"):
            playoffs_repo = PlayoffsRepository(session)
            playoffs_count = await seed_playoffs(playoffs_repo)
            summary_lines.append(f" - Серий плей-офф (historical_playoffs_series): {playoffs_count}")

        if target in ("all", "honors"):
            honors_repo = HonorsRepository(session)
            honors_count = await seed_honors(honors_repo)
            summary_lines.append(f" - Символических сборных (historical_honors_rosters): {honors_count}")

        if target in ("all", "all_star"):
            all_star_repo = AllStarRepository(session)
            games_count, rosters_count = await seed_all_star(all_star_repo)
            summary_lines.append(f" - Матчей звезд (historical_all_star_games): {games_count}")
            summary_lines.append(f" - Игроков звездных матчей (historical_all_star_rosters): {rosters_count}")

        if target in ("all", "ratings"):
            ratings_repo = TeamRatingsRepository(session)
            ratings_count = await seed_team_ratings(ratings_repo)
            summary_lines.append(f" - Рейтингов команд (team_ratings): {ratings_count}")

        if target in ("all", "champions"):
            champion_repo = ChampionRosterRepository(session)
            champions_count = await seed_champions(champion_repo)
            summary_lines.append(f" - Ростеров чемпионов (historical_champion_rosters): {champions_count}")

    print("\n🎉 Сидинг базы данных успешно завершен!")
    print("📊 Итоговая статистика:\n" + "\n".join(summary_lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NBA Bot database seeding script")
    parser.add_argument(
        "--target",
        choices=["all", "players", "teams", "archive", "league_context", "drafts", "standings", "playoffs", "honors", "all_star", "ratings", "champions"],
        default="all",
        help="Specify which dataset to seed into SQLite database (default: all)",
    )
    args = parser.parse_args()
    asyncio.run(main(target=args.target))
