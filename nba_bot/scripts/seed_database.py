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

from nba_api.stats.static import players as nba_players, teams as nba_teams

from bot.analytics.rules.draft_history import get_historical_draft
from bot.analytics.rules.standings_history import get_historical_standings
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.draft_repository import DraftRepository
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.standings_repository import StandingsRepository
from bot.database.repositories.team import TeamRepository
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
    """Fetch players from nba_api and seed players table via PlayerRepository.

    Args:
        player_repo: Initialized PlayerRepository instance.

    Returns:
        Total number of players in the database.
    """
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
        })

    # Ensure registered 39 young prospects/rookies (990001–990020 and 2024/2025 rookies)
    young_talents = [
        {"id": 990000 + i, "full_name": f"Young Prospect {i}", "first_name": "Young", "last_name": f"Prospect {i}", "is_active": True, "team_id": 1610612737 + (i % 30)}
        for i in range(1, 21)
    ]
    rookie_stars = [
        {"id": 1642258, "full_name": "Zaccharie Risacher", "first_name": "Zaccharie", "last_name": "Risacher", "is_active": True, "team_id": 1610612737},
        {"id": 1642259, "full_name": "Alex Sarr", "first_name": "Alex", "last_name": "Sarr", "is_active": True, "team_id": 1610612764},
        {"id": 1642263, "full_name": "Reed Sheppard", "first_name": "Reed", "last_name": "Sheppard", "is_active": True, "team_id": 1610612745},
        {"id": 1642264, "full_name": "Stephon Castle", "first_name": "Stephon", "last_name": "Castle", "is_active": True, "team_id": 1610612759},
        {"id": 1641824, "full_name": "Matas Buzelis", "first_name": "Matas", "last_name": "Buzelis", "is_active": True, "team_id": 1610612741},
        {"id": 1642261, "full_name": "Dalton Knecht", "first_name": "Dalton", "last_name": "Knecht", "is_active": True, "team_id": 1610612747},
        {"id": 1642355, "full_name": "Bronny James", "first_name": "Bronny", "last_name": "James", "is_active": True, "team_id": 1610612747},
        {"id": 1642843, "full_name": "Cooper Flagg", "first_name": "Cooper", "last_name": "Flagg", "is_active": True, "team_id": 1610612742},
        {"id": 1642844, "full_name": "Dylan Harper", "first_name": "Dylan", "last_name": "Harper", "is_active": True, "team_id": 1610612759},
        {"id": 1642845, "full_name": "V.J. Edgecombe", "first_name": "V.J.", "last_name": "Edgecombe", "is_active": True, "team_id": 1610612755},
        {"id": 1642851, "full_name": "Kon Knueppel", "first_name": "Kon", "last_name": "Knueppel", "is_active": True, "team_id": 1610612766},
        {"id": 1642907, "full_name": "Cedric Coward", "first_name": "Cedric", "last_name": "Coward", "is_active": True, "team_id": 1610612763},
        {"id": 1642846, "full_name": "Ace Bailey", "first_name": "Ace", "last_name": "Bailey", "is_active": True, "team_id": 1610612762},
        {"id": 1642847, "full_name": "Tre Johnson", "first_name": "Tre", "last_name": "Johnson", "is_active": True, "team_id": 1610612764},
        {"id": 1642848, "full_name": "Drake Powell", "first_name": "Drake", "last_name": "Powell", "is_active": True, "team_id": 1610612751},
        {"id": 1642849, "full_name": "Nolan Traore", "first_name": "Nolan", "last_name": "Traore", "is_active": True, "team_id": 1610612765},
        {"id": 1642850, "full_name": "Egor Demin", "first_name": "Egor", "last_name": "Demin", "is_active": True, "team_id": 1610612741},
        {"id": 1642852, "full_name": "Karter Knox", "first_name": "Karter", "last_name": "Knox", "is_active": True, "team_id": 1610612750},
        {"id": 1642853, "full_name": "Boogie Fland", "first_name": "Boogie", "last_name": "Fland", "is_active": True, "team_id": 1610612758},
    ]
    existing_ids = {p["id"] for p in players_data}
    for yt in young_talents + rookie_stars:
        if yt["id"] not in existing_ids:
            players_data.append(yt)
            existing_ids.add(yt["id"])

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
    """Seed all historical NBA drafts (1947–2026) with full 30 picks per round."""
    print("⏳ Заполнение таблицы historical_draft_picks (1947–2026)...")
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


async def seed_standings(standings_repo: StandingsRepository) -> int:
    """Seed all historical NBA standings (1946–2026)."""
    print("⏳ Заполнение таблицы historical_standings (1946–2026)...")
    standings_data = []
    for yr in range(1946, 2027):
        season_str = f"{yr}-{str(yr + 1)[2:]}"
        st = get_historical_standings(season_str)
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


async def main(target: str = "all") -> None:
    """Initialize DB schema and run seeding for specified target.

    Args:
        target: Seeding target ('all', 'players', 'teams', 'archive', 'league_context', 'drafts', 'standings').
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

    print("\n🎉 Сидинг базы данных успешно завершен!")
    print("📊 Итоговая статистика:\n" + "\n".join(summary_lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NBA Bot database seeding script")
    parser.add_argument(
        "--target",
        choices=["all", "players", "teams", "archive", "league_context", "drafts", "standings"],
        default="all",
        help="Specify which dataset to seed into SQLite database (default: all)",
    )
    args = parser.parse_args()
    asyncio.run(main(target=args.target))

